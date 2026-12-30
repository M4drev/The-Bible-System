"""Persistência local no LanceDB embutido com vetores 768D, FTS em português e atomicidade por video_id."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from datetime import datetime, timezone
import math
from pathlib import Path
import re
from typing import Any, Sequence
import unicodedata

from .contracts import (
    DEFAULT_EMBEDDING_MODEL,
    EMBEDDING_DIMENSION,
    USFM_BOOK_IDS,
    BibleReference,
    Chunk,
    SearchHit,
)
from .ports import SearchFilters, SearchQuery
from .retrieval import (
    DEFAULT_RRF_K,
    deduplicate_overlapping_hits,
    fuse_rankings_rrf,
)

CHUNKS_TABLE_NAME = "sermon_chunks"
INDEX_META_TABLE_NAME = "sermon_index_meta"
FTS_LANGUAGE = "Portuguese"
_USFM_FILTER_SET = frozenset(USFM_BOOK_IDS)

_SAFE_VERSION_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$")
_SAFE_IDENTIFIER_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:-]{0,127}$")


class RepositoryError(RuntimeError):
    """Erro operacional de persistência no repositório LanceDB."""


class IndexCompatibilityError(ValueError):
    """Tentativa de misturar versões de índice, dimensões ou modelos de embedding incompatíveis."""


@dataclass(frozen=True)
class IndexMetadata:
    index_version: str
    embedding_model: str
    embedding_dim: int
    fts_language: str
    created_at: str


def validate_index_version(index_version: str) -> str:
    if not isinstance(index_version, str) or not _SAFE_VERSION_RE.match(index_version):
        raise ValueError(
            f"index_version inválido: '{index_version}'. Use apenas letras, dígitos, '.', '_' ou '-' (1..64 chars)."
        )
    return index_version


def validate_safe_identifier(value: str, field_name: str) -> str:
    if not isinstance(value, str) or not _SAFE_IDENTIFIER_RE.match(value):
        raise ValueError(
            f"Identificador inválido em '{field_name}': '{value}'. "
            "Permitidos apenas caracteres seguros [A-Za-z0-9._:-] (1..128 chars)."
        )
    return value


def _sql_string_literal(value: str) -> str:
    escaped = value.replace("'", "''")
    return f"'{escaped}'"


def _strip_diacritics(text: str) -> str:
    return "".join(
        ch for ch in unicodedata.normalize("NFD", text) if unicodedata.category(ch) != "Mn"
    )


def normalize_portuguese_fts_query(query_text: str) -> str:
    """Expande sufixos nominais sem acento (-cao/-coes/-sao/-soes) para o stemmer Snowball pt-BR do LanceDB.

    No LanceDB 0.42.x, o analisador FTS executa `Snowball(Portuguese)` antes de `AsciiFolding`.
    Palavras longas acentuadas no índice (ex.: 'reconciliação', 'justificação') são reduzidas ao
    radical ('reconcili', 'justific'), mas consultas digitadas sem acento ('reconciliacoes',
    'justificacao') não ativam a regra `-ação` sem `çã`. Esta normalização bidirecional garante
    match tanto em textos cultos acentuados quanto em legendas ASR sem acento.
    """
    if not isinstance(query_text, str) or not query_text.strip():
        raise ValueError("query_text deve ser texto não vazio.")

    expanded: list[str] = []
    seen: set[str] = set()

    def _push(word: str) -> None:
        clean = word.strip().lower()
        if clean and clean not in seen:
            seen.add(clean)
            expanded.append(clean)

    for token in re.findall(r"\w+", query_text, flags=re.UNICODE):
        _push(token)
        folded = _strip_diacritics(token).lower()
        _push(folded)
        if folded.endswith("coes") and len(folded) > 5:
            _push(folded[:-4] + "ções")
            _push(folded[:-4] + "cao")
        elif folded.endswith("cao") and len(folded) > 4:
            _push(folded[:-3] + "ção")
        elif folded.endswith("soes") and len(folded) > 5:
            _push(folded[:-4] + "sões")
            _push(folded[:-4] + "sao")
        elif folded.endswith("sao") and len(folded) > 4:
            _push(folded[:-3] + "são")
        elif folded.endswith("oes") and len(folded) > 4:
            _push(folded[:-3] + "ões")

    return " ".join(expanded) if expanded else query_text.strip()


def resolve_versioned_lancedb_dir(base_dir: Path | str, index_version: str) -> Path:
    """Resolve `<base_dir>/<index_version>.lancedb` bloqueando path traversal e symlinks."""
    clean_version = validate_index_version(index_version)
    base_path = Path(base_dir)
    if base_path.exists() and base_path.is_symlink():
        raise ValueError(f"Diretório-base do índice não pode ser link simbólico: '{base_path}'.")
    target = base_path / f"{clean_version}.lancedb"
    if target.exists() and target.is_symlink():
        raise ValueError(f"Diretório LanceDB não pode ser link simbólico: '{target}'.")
    return target


def _build_arrow_schemas() -> tuple[Any, Any]:
    import pyarrow as pa

    bible_ref_struct = pa.struct([
        pa.field("book_id", pa.string(), nullable=False),
        pa.field("chapter", pa.int32(), nullable=False),
        pa.field("verse_start", pa.int32(), nullable=True),
        pa.field("verse_end", pa.int32(), nullable=True),
        pa.field("label", pa.string(), nullable=False),
        pa.field("mention_type", pa.string(), nullable=False),
    ])

    chunk_schema = pa.schema([
        pa.field("chunk_id", pa.string(), nullable=False),
        pa.field("video_id", pa.string(), nullable=False),
        pa.field("video_title", pa.string(), nullable=False),
        pa.field("preacher_name", pa.string(), nullable=False),
        pa.field("segment_ids", pa.list_(pa.field("item", pa.string(), nullable=False)), nullable=False),
        pa.field("start_sec", pa.float64(), nullable=False),
        pa.field("end_sec", pa.float64(), nullable=False),
        pa.field("language", pa.string(), nullable=False),
        pa.field("topic", pa.string(), nullable=False),
        pa.field("bible_references", pa.list_(pa.field("item", bible_ref_struct, nullable=False)), nullable=False),
        pa.field("text_original", pa.string(), nullable=False),
        pa.field("text_clean", pa.string(), nullable=False),
        pa.field("context_description", pa.string(), nullable=False),
        pa.field("text_search", pa.string(), nullable=False),
        pa.field("text_embedding", pa.string(), nullable=False),
        pa.field("source_hash", pa.string(), nullable=False),
        pa.field("index_version", pa.string(), nullable=False),
        pa.field("created_at", pa.string(), nullable=False),
        # O motor colunar do LanceDB persiste vetores FixedSizeList<Float32, D> com subcampo
        # interno `item: float` (value_field.nullable=True), mantendo a coluna `embedding`
        # como `not null`; a finitude e dimensão exata das 768 coordenadas são validadas em Python.
        pa.field(
            "embedding",
            pa.list_(pa.float32(), EMBEDDING_DIMENSION),
            nullable=False,
        ),
        pa.field("embedding_model", pa.string(), nullable=False),
        pa.field("embedding_dim", pa.int32(), nullable=False),
    ])

    meta_schema = pa.schema([
        pa.field("index_version", pa.string(), nullable=False),
        pa.field("embedding_model", pa.string(), nullable=False),
        pa.field("embedding_dim", pa.int32(), nullable=False),
        pa.field("fts_language", pa.string(), nullable=False),
        pa.field("created_at", pa.string(), nullable=False),
    ])
    return chunk_schema, meta_schema


def _chunk_to_arrow_row(chunk: Chunk) -> dict[str, Any]:
    return {
        "chunk_id": chunk.chunk_id,
        "video_id": chunk.video_id,
        "video_title": chunk.video_title,
        "preacher_name": chunk.preacher_name,
        "segment_ids": list(chunk.segment_ids),
        "start_sec": float(chunk.start_sec),
        "end_sec": float(chunk.end_sec),
        "language": chunk.language,
        "topic": chunk.topic,
        "bible_references": [
            {
                "book_id": ref.book_id,
                "chapter": int(ref.chapter),
                "verse_start": int(ref.verse_start) if ref.verse_start is not None else None,
                "verse_end": int(ref.verse_end) if ref.verse_end is not None else None,
                "label": ref.label,
                "mention_type": ref.mention_type,
            }
            for ref in chunk.bible_references
        ],
        "text_original": chunk.text_original,
        "text_clean": chunk.text_clean,
        "context_description": chunk.context_description,
        "text_search": chunk.text_search,
        "text_embedding": chunk.text_embedding,
        "source_hash": chunk.source_hash,
        "index_version": chunk.index_version,
        "created_at": chunk.created_at,
        "embedding": [float(v) for v in chunk.embedding],
        "embedding_model": chunk.embedding_model,
        "embedding_dim": int(chunk.embedding_dim),
    }


def _row_to_chunk(row: dict[str, Any]) -> Chunk:
    return Chunk(
        video_id=row["video_id"],
        video_title=row["video_title"],
        preacher_name=row["preacher_name"],
        chunk_id=row["chunk_id"],
        segment_ids=tuple(row["segment_ids"]),
        start_sec=float(row["start_sec"]),
        end_sec=float(row["end_sec"]),
        language=row["language"],
        topic=row["topic"],
        bible_references=tuple(
            BibleReference(
                book_id=ref["book_id"],
                chapter=int(ref["chapter"]),
                verse_start=int(ref["verse_start"]) if ref["verse_start"] is not None else None,
                verse_end=int(ref["verse_end"]) if ref["verse_end"] is not None else None,
                label=ref["label"],
                mention_type=ref["mention_type"],
            )
            for ref in row["bible_references"]
        ),
        text_original=row["text_original"],
        text_clean=row["text_clean"],
        context_description=row["context_description"],
        text_search=row["text_search"],
        text_embedding=row["text_embedding"],
        source_hash=row["source_hash"],
        index_version=row["index_version"],
        created_at=row["created_at"],
        embedding=tuple(float(v) for v in row["embedding"]),
        embedding_model=row["embedding_model"],
        embedding_dim=int(row["embedding_dim"]),
    )


def _row_to_search_hit(
    row: dict[str, Any],
    *,
    score: float,
    lexical_rank: int | None,
    vector_rank: int | None,
    lexical_score: float | None = None,
    vector_score: float | None = None,
) -> SearchHit:
    return SearchHit(
        chunk_id=row["chunk_id"],
        video_id=row["video_id"],
        video_title=row["video_title"],
        preacher_name=row["preacher_name"],
        segment_ids=tuple(row["segment_ids"]),
        start_sec=float(row["start_sec"]),
        end_sec=float(row["end_sec"]),
        language=row["language"],
        topic=row["topic"],
        bible_references=tuple(
            BibleReference(
                book_id=ref["book_id"],
                chapter=int(ref["chapter"]),
                verse_start=int(ref["verse_start"]) if ref["verse_start"] is not None else None,
                verse_end=int(ref["verse_end"]) if ref["verse_end"] is not None else None,
                label=ref["label"],
                mention_type=ref["mention_type"],
            )
            for ref in row["bible_references"]
        ),
        text_original=row["text_original"],
        score=score,
        lexical_rank=lexical_rank,
        vector_rank=vector_rank,
        lexical_score=lexical_score,
        vector_score=vector_score,
    )


def _assert_no_symlink_in_path(path: Path) -> None:
    current = path
    while True:
        if current.exists() and current.is_symlink():
            raise ValueError(f"Link simbólico não permitido no caminho do índice LanceDB: '{current}'.")
        parent = current.parent
        if parent == current:
            break
        current = parent


class LanceDbSearchRepository:
    """Repositório LanceDB embutido com isolamento de versão/modelo, FTS pt-BR e transações por video_id."""

    def __init__(
        self,
        db_dir: Path | str,
        *,
        index_version: str,
        embedding_model: str = DEFAULT_EMBEDDING_MODEL,
        rrf_k: int = DEFAULT_RRF_K,
        max_overlap_ratio: float = 0.0,
        clock: Any = None,
    ) -> None:
        self._index_version = validate_index_version(index_version)
        if not isinstance(embedding_model, str) or not embedding_model.strip():
            raise ValueError("embedding_model deve ser texto não vazio.")
        if isinstance(rrf_k, bool) or not isinstance(rrf_k, int) or rrf_k < 1:
            raise ValueError("rrf_k deve ser inteiro >= 1.")
        if (
            isinstance(max_overlap_ratio, bool)
            or not isinstance(max_overlap_ratio, (int, float))
            or not math.isfinite(max_overlap_ratio)
            or max_overlap_ratio < 0.0
            or max_overlap_ratio >= 1.0
        ):
            raise ValueError("max_overlap_ratio deve ser número finito no intervalo [0.0, 1.0).")
        self._embedding_model = embedding_model.strip()
        self._rrf_k = rrf_k
        self._max_overlap_ratio = float(max_overlap_ratio)
        self._clock = clock

        db_path = Path(db_dir)
        _assert_no_symlink_in_path(db_path)
        db_path.mkdir(parents=True, exist_ok=True)
        self._db_dir = db_path.resolve()

        import lancedb

        self._chunk_schema, self._meta_schema = _build_arrow_schemas()
        self._db = lancedb.connect(str(self._db_dir))
        self._metadata = self._init_or_validate_metadata()
        self._table = self._init_or_open_chunks_table()

    @classmethod
    def open_versioned(
        cls,
        base_dir: Path | str,
        *,
        index_version: str,
        embedding_model: str = DEFAULT_EMBEDDING_MODEL,
        rrf_k: int = DEFAULT_RRF_K,
        max_overlap_ratio: float = 0.0,
        clock: Any = None,
    ) -> LanceDbSearchRepository:
        target = resolve_versioned_lancedb_dir(base_dir, index_version)
        return cls(
            target,
            index_version=index_version,
            embedding_model=embedding_model,
            rrf_k=rrf_k,
            max_overlap_ratio=max_overlap_ratio,
            clock=clock,
        )

    @property
    def db_dir(self) -> Path:
        return self._db_dir

    @property
    def index_version(self) -> str:
        return self._index_version

    @property
    def embedding_model(self) -> str:
        return self._embedding_model

    @property
    def metadata(self) -> IndexMetadata:
        return self._metadata

    def _existing_table_names(self) -> set[str]:
        listing = self._db.list_tables()
        tables = getattr(listing, "tables", listing)
        return set(tables)

    def _now_iso(self) -> str:
        if self._clock is not None:
            return str(self._clock())
        return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

    def _init_or_validate_metadata(self) -> IndexMetadata:
        existing = self._existing_table_names()
        has_meta = INDEX_META_TABLE_NAME in existing
        has_chunks = CHUNKS_TABLE_NAME in existing

        if has_chunks and not has_meta:
            raise IndexCompatibilityError(
                f"Diretório LanceDB '{self._db_dir}' contém '{CHUNKS_TABLE_NAME}' sem metadados de versão "
                f"('{INDEX_META_TABLE_NAME}'). Recuse abrir para evitar corrupção silenciosa."
            )

        if not has_meta:
            created_at = self._now_iso()
            row = {
                "index_version": self._index_version,
                "embedding_model": self._embedding_model,
                "embedding_dim": EMBEDDING_DIMENSION,
                "fts_language": FTS_LANGUAGE,
                "created_at": created_at,
            }
            self._db.create_table(INDEX_META_TABLE_NAME, data=[row], schema=self._meta_schema)
            return IndexMetadata(
                index_version=self._index_version,
                embedding_model=self._embedding_model,
                embedding_dim=EMBEDDING_DIMENSION,
                fts_language=FTS_LANGUAGE,
                created_at=created_at,
            )

        meta_table = self._db.open_table(INDEX_META_TABLE_NAME)
        rows = meta_table.to_arrow().to_pylist()
        if len(rows) != 1:
            raise IndexCompatibilityError(
                f"Tabela '{INDEX_META_TABLE_NAME}' corrompida em '{self._db_dir}' (esperado 1 registro, encontrado {len(rows)})."
            )
        stored = rows[0]
        if stored["index_version"] != self._index_version:
            raise IndexCompatibilityError(
                f"Conflito de index_version em '{self._db_dir}': índice gravado como '{stored['index_version']}', "
                f"solicitado '{self._index_version}'. Crie um diretório separado para a nova versão."
            )
        if stored["embedding_model"] != self._embedding_model:
            raise IndexCompatibilityError(
                f"Conflito de embedding_model no índice '{self._index_version}': gravado com "
                f"'{stored['embedding_model']}', solicitado '{self._embedding_model}'. "
                "Modelos diferentes não compartilham o mesmo índice."
            )
        if int(stored["embedding_dim"]) != EMBEDDING_DIMENSION:
            raise IndexCompatibilityError(
                f"Dimensão incompatível no índice '{self._index_version}': gravado {stored['embedding_dim']}D, "
                f"esperado {EMBEDDING_DIMENSION}D."
            )

        return IndexMetadata(
            index_version=stored["index_version"],
            embedding_model=stored["embedding_model"],
            embedding_dim=int(stored["embedding_dim"]),
            fts_language=stored["fts_language"],
            created_at=stored["created_at"],
        )

    def _assert_chunks_table_schema(self, actual_schema: Any) -> None:
        if actual_schema.equals(self._chunk_schema, check_metadata=False):
            return
        detail = f"colunas obtidas={len(actual_schema)}, esperadas={len(self._chunk_schema)}"
        for actual_field, expected_field in zip(actual_schema, self._chunk_schema):
            if not actual_field.equals(expected_field, check_metadata=False):
                detail = f"campo '{expected_field.name}': obtido {actual_field!r}, esperado {expected_field!r}"
                break
        raise IndexCompatibilityError(
            f"Schema PyArrow de '{CHUNKS_TABLE_NAME}' em '{self._db_dir}' diverge do contrato da T19 ({detail})."
        )

    def _init_or_open_chunks_table(self) -> Any:
        existing = self._existing_table_names()
        if CHUNKS_TABLE_NAME not in existing:
            table = self._db.create_table(CHUNKS_TABLE_NAME, schema=self._chunk_schema)
            self._assert_chunks_table_schema(table.schema)
            self._ensure_fts_index(table)
            return table
        table = self._db.open_table(CHUNKS_TABLE_NAME)
        self._assert_chunks_table_schema(table.schema)
        return table

    def _ensure_fts_index(self, table: Any | None = None) -> None:
        from lancedb.index import FTS

        target = table if table is not None else self._table
        target.create_index(
            "text_search",
            config=FTS(
                language=FTS_LANGUAGE,
                stem=True,
                ascii_folding=True,
            ),
            replace=True,
        )

    def count_chunks(self, video_id: str | None = None) -> int:
        if video_id is None:
            return int(self._table.count_rows())
        clean_id = validate_safe_identifier(video_id, "video_id")
        return int(self._table.count_rows(f"video_id = {_sql_string_literal(clean_id)}"))

    def list_video_ids(self) -> tuple[str, ...]:
        if self.count_chunks() == 0:
            return ()
        rows = self._table.search().select(["video_id"]).to_list()
        return tuple(sorted({row["video_id"] for row in rows}))

    def get_video_source_hash(self, video_id: str) -> str | None:
        clean_id = validate_safe_identifier(video_id, "video_id")
        rows = (
            self._table.search()
            .where(f"video_id = {_sql_string_literal(clean_id)}")
            .select(["source_hash"])
            .limit(1)
            .to_list()
        )
        if not rows:
            return None
        return str(rows[0]["source_hash"])

    def get_video_chunks(self, video_id: str) -> tuple[Chunk, ...]:
        clean_id = validate_safe_identifier(video_id, "video_id")
        rows = (
            self._table.search()
            .where(f"video_id = {_sql_string_literal(clean_id)}")
            .to_list()
        )
        chunks = [_row_to_chunk(row) for row in rows]
        chunks.sort(key=lambda c: (c.start_sec, c.chunk_id))
        return tuple(chunks)

    def _validate_batch_before_upsert(
        self,
        video_id: str,
        chunks: Sequence[Chunk],
    ) -> list[dict[str, Any]]:
        if not isinstance(chunks, (list, tuple)) or not chunks:
            raise ValueError(
                "upsert_video_chunks exige ao menos um Chunk válido (para excluir um vídeo, use remove_video)."
            )

        seen_chunk_ids: set[str] = set()
        expected_source_hash: str | None = None
        rows: list[dict[str, Any]] = []

        for pos, chunk in enumerate(chunks):
            if not isinstance(chunk, Chunk):
                raise TypeError(f"Item #{pos} em upsert_video_chunks não é instância de Chunk.")
            validate_safe_identifier(chunk.chunk_id, "chunk_id")
            if chunk.video_id != video_id:
                raise ValueError(
                    f"Chunk '{chunk.chunk_id}' pertence a video_id='{chunk.video_id}', mas o upsert foi chamado para '{video_id}'."
                )
            if chunk.index_version != self._index_version:
                raise IndexCompatibilityError(
                    f"Chunk '{chunk.chunk_id}' possui index_version='{chunk.index_version}', incompatível com o índice '{self._index_version}'."
                )
            if chunk.embedding_model != self._embedding_model:
                raise IndexCompatibilityError(
                    f"Chunk '{chunk.chunk_id}' foi gerado com '{chunk.embedding_model}', incompatível com o índice '{self._embedding_model}'."
                )
            if chunk.embedding_dim != EMBEDDING_DIMENSION or len(chunk.embedding) != EMBEDDING_DIMENSION:
                raise ValueError(
                    f"Chunk '{chunk.chunk_id}' deve conter vetor de {EMBEDDING_DIMENSION} dimensões."
                )
            if chunk.chunk_id in seen_chunk_ids:
                raise ValueError(f"chunk_id duplicado no mesmo lote de upsert: '{chunk.chunk_id}'.")
            seen_chunk_ids.add(chunk.chunk_id)

            if expected_source_hash is None:
                expected_source_hash = chunk.source_hash
            elif chunk.source_hash != expected_source_hash:
                raise ValueError(
                    f"Todos os chunks de '{video_id}' no mesmo upsert devem compartilhar o mesmo source_hash."
                )

            rows.append(_chunk_to_arrow_row(chunk))

        return rows

    def upsert_video_chunks(self, video_id: str, chunks: Sequence[Chunk]) -> None:
        """Substitui atomicamente todos os chunks de `video_id` em uma única transação LanceDB."""
        import pyarrow as pa

        clean_id = validate_safe_identifier(video_id, "video_id")
        rows = self._validate_batch_before_upsert(clean_id, chunks)
        arrow_batch = pa.Table.from_pylist(rows, schema=self._chunk_schema)

        predicate = f"video_id = {_sql_string_literal(clean_id)}"
        (
            self._table.merge_insert("chunk_id")
            .when_matched_update_all()
            .when_not_matched_insert_all()
            .when_not_matched_by_source_delete(predicate)
            .execute(arrow_batch)
        )
        self._ensure_fts_index()

    def remove_video(self, video_id: str) -> None:
        """Remove atomicamente todos os chunks pertencentes a `video_id`."""
        clean_id = validate_safe_identifier(video_id, "video_id")
        self._table.delete(f"video_id = {_sql_string_literal(clean_id)}")
        self._ensure_fts_index()

    def get_chunks_by_ids(self, chunk_ids: Sequence[str]) -> tuple[SearchHit, ...]:
        if not isinstance(chunk_ids, (list, tuple)):
            raise ValueError("chunk_ids deve ser sequência de strings.")
        if not chunk_ids:
            return ()

        ordered_unique: list[str] = []
        seen: set[str] = set()
        for raw_id in chunk_ids:
            clean = validate_safe_identifier(raw_id, "chunk_ids[]")
            if clean not in seen:
                seen.add(clean)
                ordered_unique.append(clean)

        in_literals = ", ".join(_sql_string_literal(cid) for cid in ordered_unique)
        rows = (
            self._table.search()
            .where(f"chunk_id IN ({in_literals})")
            .to_list()
        )
        by_id = {row["chunk_id"]: row for row in rows}

        hits: list[SearchHit] = []
        for cid in ordered_unique:
            row = by_id.get(cid)
            if row is None:
                continue
            rank = len(hits) + 1
            hits.append(
                _row_to_search_hit(
                    row,
                    score=1.0,
                    lexical_rank=rank,
                    vector_rank=None,
                )
            )
        return tuple(hits)

    @staticmethod
    def _validate_query_vector(query_vector: Sequence[float] | None) -> list[float]:
        if not isinstance(query_vector, (list, tuple)) or len(query_vector) != EMBEDDING_DIMENSION:
            raise ValueError(f"query_vector deve conter exatamente {EMBEDDING_DIMENSION} coordenadas.")
        coords: list[float] = []
        for raw in query_vector:
            if isinstance(raw, bool) or not isinstance(raw, (int, float)) or not math.isfinite(raw):
                raise ValueError("query_vector contém valores inválidos ou não finitos.")
            coords.append(float(raw))
        return coords

    @staticmethod
    def _validate_search_filters(filters: SearchFilters | None) -> None:
        if filters is None:
            return
        if not isinstance(filters, SearchFilters):
            raise TypeError("SearchQuery.filters deve ser instância de SearchFilters ou None.")
        if filters.video_ids is not None:
            if not isinstance(filters.video_ids, (list, tuple)):
                raise ValueError("SearchFilters.video_ids deve ser sequência de strings.")
            for vid in filters.video_ids:
                validate_safe_identifier(vid, "filters.video_ids[]")
        if filters.preacher_names is not None:
            if not isinstance(filters.preacher_names, (list, tuple)):
                raise ValueError("SearchFilters.preacher_names deve ser sequência de strings.")
            for name in filters.preacher_names:
                if not isinstance(name, str) or not name.strip():
                    raise ValueError("SearchFilters.preacher_names[] deve ser texto não vazio.")
        if filters.book_id is not None:
            if not isinstance(filters.book_id, str) or filters.book_id not in _USFM_FILTER_SET:
                raise ValueError(f"book_id USFM inválido em SearchFilters: '{filters.book_id}'.")
        if filters.chapter is not None:
            if isinstance(filters.chapter, bool) or not isinstance(filters.chapter, int) or filters.chapter < 1:
                raise ValueError("SearchFilters.chapter deve ser inteiro >= 1.")
            if filters.book_id is None:
                raise ValueError("SearchFilters.chapter exige book_id USFM definido.")

    def _resolve_filter_where_clause(self, filters: SearchFilters | None) -> tuple[bool, str | None]:
        """Resolve pré-filtro SQL seguro para FTS e vetor (incluindo projeção USFM em bible_references)."""
        if filters is None:
            return True, None

        if filters.video_ids is not None and len(filters.video_ids) == 0:
            return False, None
        if filters.preacher_names is not None and len(filters.preacher_names) == 0:
            return False, None

        clauses: list[str] = []
        if filters.video_ids is not None:
            vids = ", ".join(_sql_string_literal(vid) for vid in dict.fromkeys(filters.video_ids))
            clauses.append(f"video_id IN ({vids})")
        if filters.preacher_names is not None:
            names = ", ".join(
                _sql_string_literal(name.strip())
                for name in dict.fromkeys(n.strip() for n in filters.preacher_names)
            )
            clauses.append(f"preacher_name IN ({names})")

        scalar_where = " AND ".join(clauses) if clauses else None

        if filters.book_id is None:
            return True, scalar_where

        scan = self._table.search()
        if scalar_where is not None:
            scan = scan.where(scalar_where)
        rows = scan.select(["chunk_id", "bible_references"]).to_list()

        matching_ids: list[str] = []
        for row in rows:
            refs = row.get("bible_references") or ()
            if any(
                ref["book_id"] == filters.book_id
                and (filters.chapter is None or int(ref["chapter"]) == filters.chapter)
                for ref in refs
            ):
                matching_ids.append(validate_safe_identifier(row["chunk_id"], "chunk_id"))

        if not matching_ids:
            return False, None

        in_literals = ", ".join(_sql_string_literal(cid) for cid in dict.fromkeys(matching_ids))
        return True, f"chunk_id IN ({in_literals})"

    def _search_lexical_candidates(
        self,
        query_text: str,
        *,
        limit: int,
        where_clause: str | None = None,
    ) -> tuple[SearchHit, ...]:
        if not re.findall(r"\w+", query_text, flags=re.UNICODE):
            return ()
        normalized_query = normalize_portuguese_fts_query(query_text)
        builder = self._table.search(
            normalized_query,
            query_type="fts",
            fts_columns="text_search",
        )
        if where_clause is not None:
            builder = builder.where(where_clause, prefilter=True)
        rows = builder.limit(limit).to_list()

        hits: list[SearchHit] = []
        for rank, row in enumerate(rows, 1):
            raw_score = float(row.get("_score", 0.0))
            safe_score = raw_score if math.isfinite(raw_score) and raw_score >= 0.0 else 0.0
            hits.append(
                _row_to_search_hit(
                    row,
                    score=safe_score,
                    lexical_rank=rank,
                    vector_rank=None,
                    lexical_score=safe_score,
                    vector_score=None,
                )
            )
        return tuple(hits)

    def _search_vector_candidates(
        self,
        coords: list[float],
        *,
        limit: int,
        where_clause: str | None = None,
    ) -> tuple[SearchHit, ...]:
        builder = self._table.search(coords, vector_column_name="embedding").metric("cosine")
        if where_clause is not None:
            builder = builder.where(where_clause, prefilter=True)
        rows = builder.limit(limit).to_list()

        hits: list[SearchHit] = []
        for rank, row in enumerate(rows, 1):
            dist = float(row.get("_distance", 1.0))
            similarity = max(0.0, 1.0 - dist) if math.isfinite(dist) else 0.0
            hits.append(
                _row_to_search_hit(
                    row,
                    score=similarity,
                    lexical_rank=None,
                    vector_rank=rank,
                    lexical_score=None,
                    vector_score=similarity,
                )
            )
        return tuple(hits)

    def probe_fts(self, query_text: str, *, limit: int = 10) -> tuple[SearchHit, ...]:
        """Consulta direta ao índice FTS/BM25 em português (inspeção/verificação do índice da T19)."""
        if not isinstance(query_text, str) or not query_text.strip():
            raise ValueError("query_text deve ser texto não vazio.")
        if isinstance(limit, bool) or not isinstance(limit, int) or limit < 1:
            raise ValueError("limit deve ser inteiro >= 1.")
        if self.count_chunks() == 0:
            return ()
        return self._search_lexical_candidates(query_text, limit=limit)

    def probe_vector(
        self,
        query_vector: Sequence[float],
        *,
        limit: int = 10,
    ) -> tuple[SearchHit, ...]:
        """Consulta direta à coluna vetorial 768D por cosseno (inspeção/verificação do índice da T19)."""
        coords = self._validate_query_vector(query_vector)
        if isinstance(limit, bool) or not isinstance(limit, int) or limit < 1:
            raise ValueError("limit deve ser inteiro >= 1.")
        if self.count_chunks() == 0:
            return ()
        return self._search_vector_candidates(coords, limit=limit)

    def search(self, query: SearchQuery) -> tuple[SearchHit, ...]:
        """Executa recuperação léxica (BM25), vetorial (768D) ou híbrida paralela (RRF) com deduplicação de overlap."""
        if not isinstance(query, SearchQuery):
            raise TypeError("query deve ser instância de SearchQuery.")
        if not isinstance(query.text, str) or not query.text.strip():
            raise ValueError("SearchQuery.text deve ser texto não vazio.")
        if query.mode not in ("hybrid_rrf", "lexical_bm25", "vector"):
            raise ValueError(f"SearchMode inválido: '{query.mode}'.")
        if isinstance(query.top_k, bool) or not isinstance(query.top_k, int) or query.top_k < 1:
            raise ValueError("SearchQuery.top_k deve ser inteiro >= 1.")
        if (
            isinstance(query.candidate_pool_size, bool)
            or not isinstance(query.candidate_pool_size, int)
            or query.candidate_pool_size < 1
        ):
            raise ValueError("SearchQuery.candidate_pool_size deve ser inteiro >= 1.")

        self._validate_search_filters(query.filters)
        coords: list[float] | None = None
        if query.mode in ("vector", "hybrid_rrf"):
            coords = self._validate_query_vector(query.query_embedding)

        if self.count_chunks() == 0:
            return ()

        possible, where_clause = self._resolve_filter_where_clause(query.filters)
        if not possible:
            return ()

        effective_pool = max(query.candidate_pool_size, query.top_k)

        if query.mode == "lexical_bm25":
            lexical_candidates = self._search_lexical_candidates(
                query.text,
                limit=effective_pool,
                where_clause=where_clause,
            )
            return deduplicate_overlapping_hits(
                lexical_candidates,
                top_k=query.top_k,
                max_overlap_ratio=self._max_overlap_ratio,
            )

        if query.mode == "vector":
            assert coords is not None
            vector_candidates = self._search_vector_candidates(
                coords,
                limit=effective_pool,
                where_clause=where_clause,
            )
            return deduplicate_overlapping_hits(
                vector_candidates,
                top_k=query.top_k,
                max_overlap_ratio=self._max_overlap_ratio,
            )

        assert coords is not None
        with ThreadPoolExecutor(max_workers=2, thread_name_prefix="sermon-rag-hybrid") as executor:
            lex_future = executor.submit(
                self._search_lexical_candidates,
                query.text,
                limit=effective_pool,
                where_clause=where_clause,
            )
            vec_future = executor.submit(
                self._search_vector_candidates,
                coords,
                limit=effective_pool,
                where_clause=where_clause,
            )
            lexical_candidates = lex_future.result()
            vector_candidates = vec_future.result()

        fused = fuse_rankings_rrf(
            lexical_candidates,
            vector_candidates,
            rrf_k=self._rrf_k,
        )
        return deduplicate_overlapping_hits(
            fused,
            top_k=query.top_k,
            max_overlap_ratio=self._max_overlap_ratio,
        )
