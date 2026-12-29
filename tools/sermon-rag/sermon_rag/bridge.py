"""Sessão NDJSON isolada do RAG desktop: descoberta de pastas, registro de fontes e jobs canceláveis."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import sys
import tempfile
import threading
from typing import Any, Callable, Mapping

from .agy_client import RagOperationCancelled
from .chunking import SermonChunkingService, TokenCounter, estimate_subword_tokens
from .contracts import (
    DEFAULT_EMBEDDING_MODEL,
    ChunkingMode,
    SearchLatency,
    SearchMode,
)
from .embeddings import SentenceTransformerEmbeddingProvider
from .indexing import SermonVideoIndexer, adapt_chunking_options_for_provider
from .ingestion import LocalExtractionTranscriptSource, resolve_extraction_revision_dir
from .llm_chunking import DEFAULT_CHUNKING_AGY_MODEL
from .ports import ChunkingOptions, EmbeddingProvider, SearchFilters, SearchQuery, SynthesisProvider
from .repository import (
    LanceDbSearchRepository,
    validate_index_version,
    validate_safe_identifier,
)
from .retrieval import SermonSearchService
from .synthesis import (
    DEFAULT_SYNTHESIS_AGY_MODEL,
    DEFAULT_SYNTHESIS_TOP_K,
    AntigravitySynthesisConfig,
    AntigravitySynthesisProvider,
    SermonQaService,
)

DEFAULT_DESKTOP_INDEX_VERSION = "v1"
SOURCES_REGISTRY_FILENAME = "sources.json"
MAX_DISCOVERY_DEPTH = 4
MAX_DISCOVERY_ENTRIES = 2500

EmitCallback = Callable[[str, Any], None]


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _ensure_no_symlink_ancestors(path: Path) -> None:
    current = path
    while True:
        if current.exists() and current.is_symlink():
            raise ValueError(f"Link simbólico não permitido no caminho: '{current}'.")
        parent = current.parent
        if parent == current:
            break
        current = parent


def _is_accessible_revision_folder(folder_path: str, expected_video_id: str | None = None) -> bool:
    if not folder_path:
        return False
    candidate = Path(folder_path)
    try:
        _ensure_no_symlink_ancestors(candidate)
    except ValueError:
        return False
    if not candidate.exists() or not candidate.is_dir():
        return False
    manifest_file = candidate / "manifest.json"
    if manifest_file.is_symlink() or not manifest_file.is_file():
        return False
    if expected_video_id is None:
        return True
    try:
        data = json.loads(manifest_file.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError):
        return False
    if not isinstance(data, dict):
        return False
    source = data.get("source")
    if not isinstance(source, dict):
        return False
    return source.get("id") == expected_video_id


def discover_extraction_folders(
    selected_path: Path | str,
    *,
    max_depth: int = MAX_DISCOVERY_DEPTH,
    max_entries: int = MAX_DISCOVERY_ENTRIES,
) -> tuple[Path, ...]:
    """Descobre pastas de revisão válidas a partir de uma revisão, material (`youtube-<id>`) ou pasta de downloads."""
    root = Path(selected_path).expanduser()
    _ensure_no_symlink_ancestors(root)
    if not root.exists() or not root.is_dir():
        raise ValueError(f"A pasta selecionada não existe ou não é um diretório: '{root}'.")

    if (root / "manifest.json").exists() or (root / "extractions").is_dir():
        rev = resolve_extraction_revision_dir(root)
        return (rev.resolve(strict=True),)

    discovered: list[Path] = []
    seen_resolved: set[Path] = set()
    budget = max_entries

    def _walk(current: Path, depth: int) -> None:
        nonlocal budget
        if depth > max_depth:
            return
        try:
            entries = sorted(current.iterdir(), key=lambda p: p.name.lower())
        except OSError as err:
            raise ValueError(f"Não foi possível ler a pasta '{current}'.") from err

        for entry in entries:
            budget -= 1
            if budget < 0:
                raise ValueError(
                    "A pasta selecionada contém subpastas demais. Escolha a pasta específica das gravações."
                )
            name_lower = entry.name.lower()
            if entry.name.startswith(".") or name_lower == "cortes" or entry.is_symlink():
                continue
            if not entry.is_dir():
                continue

            has_direct_manifest = (entry / "manifest.json").is_file() and not (
                entry / "manifest.json"
            ).is_symlink()
            has_extractions = (entry / "extractions").is_dir() and not (
                entry / "extractions"
            ).is_symlink()

            if has_direct_manifest or has_extractions:
                try:
                    rev = resolve_extraction_revision_dir(entry).resolve(strict=True)
                except ValueError:
                    continue
                if rev not in seen_resolved:
                    seen_resolved.add(rev)
                    discovered.append(rev)
                continue

            _walk(entry, depth + 1)

    _walk(root, 1)
    if not discovered:
        raise ValueError(
            "Nenhuma gravação com manifest.json e transcrição VTT foi encontrada na pasta selecionada. "
            "Escolha uma pasta gerada em Baixar mídia (ex.: youtube-<id> ou a pasta de downloads)."
        )
    return tuple(discovered)


@dataclass(frozen=True)
class IndexedSourceRecord:
    video_id: str
    video_title: str
    preacher_name: str
    folder_path: str
    language: str
    source_hash: str
    chunk_count: int
    indexed_at: str

    def to_storage_dict(self) -> dict[str, Any]:
        return {
            "video_id": self.video_id,
            "video_title": self.video_title,
            "preacher_name": self.preacher_name,
            "folder_path": self.folder_path,
            "language": self.language,
            "source_hash": self.source_hash,
            "chunk_count": self.chunk_count,
            "indexed_at": self.indexed_at,
        }

    def to_public_summary(self) -> dict[str, Any]:
        return {
            "video_id": self.video_id,
            "video_title": self.video_title,
            "preacher_name": self.preacher_name,
            "language": self.language,
            "chunk_count": self.chunk_count,
            "indexed_at": self.indexed_at,
            "folder_available": _is_accessible_revision_folder(self.folder_path, self.video_id),
        }

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> IndexedSourceRecord:
        video_id = validate_safe_identifier(str(data.get("video_id", "")), "video_id")
        video_title = str(data.get("video_title", "")).strip() or video_id
        preacher_name = str(data.get("preacher_name", "")).strip() or "Desconhecido"
        folder_path = str(data.get("folder_path", "")).strip()
        language = str(data.get("language", "")).strip() or "und"
        source_hash = str(data.get("source_hash", "")).strip()
        raw_count = data.get("chunk_count", 0)
        chunk_count = (
            int(raw_count)
            if not isinstance(raw_count, bool) and isinstance(raw_count, int) and raw_count >= 0
            else 0
        )
        indexed_at = str(data.get("indexed_at", "")).strip() or _utc_now_iso()
        return cls(
            video_id=video_id,
            video_title=video_title,
            preacher_name=preacher_name,
            folder_path=folder_path,
            language=language,
            source_hash=source_hash,
            chunk_count=chunk_count,
            indexed_at=indexed_at,
        )


class IndexedSourcesRegistry:
    """Registro local atômico (`sources.json`) que mapeia `video_id` para a pasta canônica autorizada."""

    def __init__(self, registry_path: Path | str) -> None:
        path = Path(registry_path)
        _ensure_no_symlink_ancestors(path)
        self._path = path
        self._lock = threading.Lock()

    @property
    def path(self) -> Path:
        return self._path

    def _read_unlocked(self) -> dict[str, Any]:
        if not self._path.exists():
            return {
                "schema_version": 1,
                "active_index_version": DEFAULT_DESKTOP_INDEX_VERSION,
                "last_folder": "",
                "indexes": {},
            }
        _ensure_no_symlink_ancestors(self._path)
        try:
            raw = json.loads(self._path.read_text(encoding="utf-8"))
        except (OSError, UnicodeDecodeError, json.JSONDecodeError):
            return {
                "schema_version": 1,
                "active_index_version": DEFAULT_DESKTOP_INDEX_VERSION,
                "last_folder": "",
                "indexes": {},
            }
        if not isinstance(raw, dict) or raw.get("schema_version") != 1:
            return {
                "schema_version": 1,
                "active_index_version": DEFAULT_DESKTOP_INDEX_VERSION,
                "last_folder": "",
                "indexes": {},
            }
        indexes = raw.get("indexes")
        return {
            "schema_version": 1,
            "active_index_version": str(
                raw.get("active_index_version") or DEFAULT_DESKTOP_INDEX_VERSION
            ),
            "last_folder": str(raw.get("last_folder") or ""),
            "indexes": indexes if isinstance(indexes, dict) else {},
        }

    def _write_unlocked(self, payload: Mapping[str, Any]) -> None:
        self._path.parent.mkdir(parents=True, exist_ok=True)
        _ensure_no_symlink_ancestors(self._path.parent)
        fd, tmp_name = tempfile.mkstemp(
            prefix=".sources-",
            suffix=".tmp",
            dir=str(self._path.parent),
        )
        tmp_path = Path(tmp_name)
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as handle:
                json.dump(payload, handle, ensure_ascii=False, indent=2)
                handle.write("\n")
                handle.flush()
                os.fsync(handle.fileno())
            os.replace(tmp_path, self._path)
        except BaseException:
            tmp_path.unlink(missing_ok=True)
            raise

    def set_active_index_version(self, index_version: str) -> None:
        clean_ver = validate_index_version(index_version)
        with self._lock:
            state = self._read_unlocked()
            if state.get("active_index_version") != clean_ver:
                state["active_index_version"] = clean_ver
                self._write_unlocked(state)

    def get_last_folder(self) -> str:
        with self._lock:
            return str(self._read_unlocked().get("last_folder") or "")

    def set_last_folder(self, folder_path: str) -> None:
        with self._lock:
            state = self._read_unlocked()
            state["last_folder"] = str(folder_path)
            self._write_unlocked(state)

    def upsert_record(self, index_version: str, record: IndexedSourceRecord) -> None:
        clean_ver = validate_index_version(index_version)
        clean_id = validate_safe_identifier(record.video_id, "video_id")
        with self._lock:
            state = self._read_unlocked()
            state["active_index_version"] = clean_ver
            indexes = dict(state.get("indexes") or {})
            ver_map = dict(indexes.get(clean_ver) or {})
            ver_map[clean_id] = record.to_storage_dict()
            indexes[clean_ver] = ver_map
            state["indexes"] = indexes
            self._write_unlocked(state)

    def remove_record(self, index_version: str, video_id: str) -> None:
        clean_ver = validate_index_version(index_version)
        clean_id = validate_safe_identifier(video_id, "video_id")
        with self._lock:
            state = self._read_unlocked()
            indexes = dict(state.get("indexes") or {})
            ver_map = dict(indexes.get(clean_ver) or {})
            if clean_id in ver_map:
                del ver_map[clean_id]
                indexes[clean_ver] = ver_map
                state["indexes"] = indexes
                self._write_unlocked(state)

    def list_records(self, index_version: str) -> dict[str, IndexedSourceRecord]:
        clean_ver = validate_index_version(index_version)
        with self._lock:
            state = self._read_unlocked()
            raw_ver = (state.get("indexes") or {}).get(clean_ver)
            if not isinstance(raw_ver, dict):
                return {}
            result: dict[str, IndexedSourceRecord] = {}
            for key, item in raw_ver.items():
                if not isinstance(item, Mapping):
                    continue
                try:
                    rec = IndexedSourceRecord.from_dict(item)
                except ValueError:
                    continue
                if rec.video_id == key:
                    result[rec.video_id] = rec
            return result


def _parse_search_filters(raw_filters: Any) -> SearchFilters | None:
    if raw_filters is None:
        return None
    if not isinstance(raw_filters, Mapping):
        raise ValueError("Campo 'filters' inválido na consulta.")

    video_ids_raw = raw_filters.get("video_ids")
    video_ids: tuple[str, ...] | None = None
    if video_ids_raw is not None:
        if not isinstance(video_ids_raw, list) or not all(
            isinstance(v, str) for v in video_ids_raw
        ):
            raise ValueError("filters.video_ids deve ser lista de strings.")
        video_ids = tuple(
            validate_safe_identifier(v.strip(), "filters.video_ids[]")
            for v in video_ids_raw
            if v.strip()
        )

    preacher_raw = raw_filters.get("preacher_names")
    preacher_names: tuple[str, ...] | None = None
    if preacher_raw is not None:
        if not isinstance(preacher_raw, list) or not all(
            isinstance(p, str) for p in preacher_raw
        ):
            raise ValueError("filters.preacher_names deve ser lista de strings.")
        preacher_names = tuple(p.strip() for p in preacher_raw if p.strip())

    book_raw = raw_filters.get("book_id")
    book_id: str | None = None
    if book_raw is not None:
        if not isinstance(book_raw, str) or not book_raw.strip():
            raise ValueError("filters.book_id deve ser código USFM válido.")
        book_id = book_raw.strip().upper()

    chapter_raw = raw_filters.get("chapter")
    chapter: int | None = None
    if chapter_raw is not None:
        if isinstance(chapter_raw, bool) or not isinstance(chapter_raw, int) or chapter_raw < 1:
            raise ValueError("filters.chapter deve ser inteiro positivo.")
        chapter = chapter_raw

    if video_ids is None and preacher_names is None and book_id is None and chapter is None:
        return None
    return SearchFilters(
        video_ids=video_ids,
        preacher_names=preacher_names,
        book_id=book_id,
        chapter=chapter,
    )


def _validate_search_mode(raw_mode: Any) -> SearchMode:
    mode = "hybrid_rrf" if raw_mode is None else raw_mode
    if mode not in ("hybrid_rrf", "lexical_bm25", "vector"):
        raise ValueError(f"Modo de busca inválido: {mode!r}.")
    return mode  # type: ignore[return-value]


def _validate_chunking_mode(raw_mode: Any) -> ChunkingMode:
    mode = "llm_contextual" if raw_mode is None else raw_mode
    if mode not in ("llm_contextual", "deterministic_baseline"):
        raise ValueError(f"Modo de segmentação inválido: {mode!r}.")
    return mode  # type: ignore[return-value]


def _validate_top_k(raw_top_k: Any, default: int = DEFAULT_SYNTHESIS_TOP_K) -> int:
    if raw_top_k is None:
        return default
    if isinstance(raw_top_k, bool) or not isinstance(raw_top_k, int) or not (1 <= raw_top_k <= 20):
        raise ValueError("top_k deve ser um inteiro entre 1 e 20.")
    return raw_top_k


class RagBridgeSession:
    """Sessão persistente e cancelável do worker RAG comunicando via eventos JSONL."""

    def __init__(
        self,
        emit: EmitCallback,
        *,
        data_dir: Path | str,
        index_version: str = DEFAULT_DESKTOP_INDEX_VERSION,
        embedding_model: str = DEFAULT_EMBEDDING_MODEL,
        local_files_only: bool = False,
        agy_executable: str = "agy",
        embedding_provider_factory: Callable[[], EmbeddingProvider] | None = None,
        synthesis_provider_factory: Callable[[threading.Event], SynthesisProvider] | None = None,
        chunking_agy_runner: Any = None,
        transcript_source: LocalExtractionTranscriptSource | None = None,
        clock: Callable[[], str] = _utc_now_iso,
    ) -> None:
        self._emit = emit
        self._data_dir = Path(data_dir).expanduser()
        _ensure_no_symlink_ancestors(self._data_dir)
        self._data_dir.mkdir(parents=True, exist_ok=True)

        self._index_version = validate_index_version(index_version)
        self._embedding_model = embedding_model.strip()
        self._local_files_only = local_files_only
        self._agy_executable = agy_executable.strip() or "agy"
        self._embedding_provider_factory = embedding_provider_factory
        self._synthesis_provider_factory = synthesis_provider_factory
        self._chunking_agy_runner = chunking_agy_runner
        self._transcript_source = transcript_source or LocalExtractionTranscriptSource()
        self._clock = clock

        self._repo_lock = threading.Lock()
        self._repository = LanceDbSearchRepository.open_versioned(
            self._data_dir,
            index_version=self._index_version,
            embedding_model=self._embedding_model,
            clock=self._clock,
        )
        self._registry = IndexedSourcesRegistry(self._data_dir / SOURCES_REGISTRY_FILENAME)
        self._registry.set_active_index_version(self._index_version)

        self._embedding_provider: EmbeddingProvider | None = None
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None

    @property
    def repository(self) -> LanceDbSearchRepository:
        return self._repository

    @property
    def registry(self) -> IndexedSourcesRegistry:
        return self._registry

    def build_state_snapshot(self) -> dict[str, Any]:
        with self._repo_lock:
            video_ids = self._repository.list_video_ids()
            total_chunks = self._repository.count_chunks()
            stored_records = self._registry.list_records(self._index_version)

            summaries: list[dict[str, Any]] = []
            for vid in video_ids:
                rec = stored_records.get(vid)
                if rec is not None:
                    actual_count = self._repository.count_chunks(vid)
                    if actual_count != rec.chunk_count:
                        rec = IndexedSourceRecord(
                            video_id=rec.video_id,
                            video_title=rec.video_title,
                            preacher_name=rec.preacher_name,
                            folder_path=rec.folder_path,
                            language=rec.language,
                            source_hash=rec.source_hash,
                            chunk_count=actual_count,
                            indexed_at=rec.indexed_at,
                        )
                    summaries.append(rec.to_public_summary())
                    continue

                chunks = self._repository.get_video_chunks(vid)
                if not chunks:
                    continue
                first = chunks[0]
                fallback = IndexedSourceRecord(
                    video_id=vid,
                    video_title=first.video_title,
                    preacher_name=first.preacher_name,
                    folder_path="",
                    language=first.language,
                    source_hash=first.source_hash,
                    chunk_count=len(chunks),
                    indexed_at=first.created_at,
                )
                summaries.append(fallback.to_public_summary())

        summaries.sort(key=lambda item: (item["video_title"].lower(), item["video_id"]))
        return {
            "index_version": self._index_version,
            "embedding_model": self._embedding_model,
            "total_videos": len(summaries),
            "total_chunks": total_chunks,
            "last_folder": self._registry.get_last_folder(),
            "videos": summaries,
        }

    def _get_or_load_embedding_provider(self, *, status_event: str | None = None) -> EmbeddingProvider:
        if self._stop.is_set():
            raise RagOperationCancelled("Operação cancelada.")
        if self._embedding_provider is not None:
            return self._embedding_provider

        if status_event is not None:
            self._emit(
                status_event,
                f"Carregando modelo local de embeddings ({self._embedding_model}) em CPU…",
            )

        if self._embedding_provider_factory is not None:
            provider = self._embedding_provider_factory()
        else:
            provider = SentenceTransformerEmbeddingProvider(
                self._embedding_model,
                local_files_only=self._local_files_only,
            )

        if self._stop.is_set():
            raise RagOperationCancelled("Operação cancelada após carregar o modelo.")
        self._embedding_provider = provider
        return provider

    def _make_token_counter(self, provider: EmbeddingProvider) -> TokenCounter:
        maker = getattr(provider, "make_token_counter", None)
        if callable(maker):
            return maker()
        return estimate_subword_tokens

    def _make_synthesis_provider(self) -> SynthesisProvider:
        if self._synthesis_provider_factory is not None:
            return self._synthesis_provider_factory(self._stop)
        config = AntigravitySynthesisConfig(
            agy_executable=self._agy_executable,
            model=DEFAULT_SYNTHESIS_AGY_MODEL,
        )
        return AntigravitySynthesisProvider(config, cancel_event=self._stop)

    def start(self, request: Mapping[str, Any]) -> None:
        action = request.get("action")
        if action == "cancel":
            self._stop.set()
            if self._thread is None or not self._thread.is_alive():
                self._emit("cancelled", "Operação cancelada. O índice existente foi preservado.")
            return

        if action == "status":
            if self._thread is not None and self._thread.is_alive():
                return
            self._emit("state", self.build_state_snapshot())
            return

        if self._thread is not None and self._thread.is_alive():
            raise ValueError("Aguarde a conclusão ou cancele a operação em andamento.")

        if action == "remove_video":
            raw_vid = request.get("video_id")
            if not isinstance(raw_vid, str) or not raw_vid.strip():
                raise ValueError("Informe o video_id da gravação a remover do índice.")
            vid = validate_safe_identifier(raw_vid.strip(), "video_id")
            with self._repo_lock:
                self._repository.remove_video(vid)
                self._registry.remove_record(self._index_version, vid)
            self._emit(
                "video_removed",
                {"video_id": vid, "state": self.build_state_snapshot()},
            )
            return

        if action not in ("index", "search", "ask"):
            raise ValueError(f"Operação RAG desconhecida: {action!r}.")

        self._stop.clear()
        self._thread = threading.Thread(
            target=self._run_worker,
            args=(action, dict(request)),
            name=f"tbs-rag-{action}",
        )
        self._thread.start()

    def _run_worker(self, action: str, request: dict[str, Any]) -> None:
        try:
            if action == "index":
                self._handle_index(request)
            elif action == "search":
                self._handle_search(request)
            elif action == "ask":
                self._handle_ask(request)
        except RagOperationCancelled:
            self._emit("cancelled", "Operação cancelada. O índice existente foi preservado.")
        except Exception as err:  # noqa: BLE001
            self._emit("error", str(err))

    def _handle_index(self, request: Mapping[str, Any]) -> None:
        raw_folder = request.get("folder")
        if not isinstance(raw_folder, str) or not raw_folder.strip():
            raise ValueError("Escolha a pasta da gravação ou de downloads para indexar.")
        mode = _validate_chunking_mode(request.get("mode"))
        force = bool(request.get("force", False))

        selected_folder = Path(raw_folder.strip()).expanduser()
        revisions = discover_extraction_folders(selected_folder)
        self._registry.set_last_folder(str(selected_folder.resolve(strict=True)))

        total = len(revisions)
        indexed_count = 0
        skipped_count = 0
        chunks_indexed = 0
        cache_dir = self._data_dir / "chunking-cache"

        for idx, rev_dir in enumerate(revisions, 1):
            if self._stop.is_set():
                raise RagOperationCancelled("Indexação cancelada.")

            base_pct = int(((idx - 1) / total) * 100)
            self._emit(
                "index_progress",
                {
                    "current": idx,
                    "total": total,
                    "percent": base_pct,
                    "video_title": rev_dir.name,
                    "stage": "Lendo manifesto e transcrição VTT…",
                },
            )

            document = self._transcript_source.load_from_extraction_folder(rev_dir)
            clean_id = validate_safe_identifier(document.video_id, "video_id")

            with self._repo_lock:
                stored_hash = self._repository.get_video_source_hash(clean_id)
                existing_chunks = (
                    self._repository.count_chunks(clean_id) if stored_hash is not None else 0
                )

            if not force and stored_hash is not None and stored_hash == document.source_hash:
                self._registry.upsert_record(
                    self._index_version,
                    IndexedSourceRecord(
                        video_id=clean_id,
                        video_title=document.video_title,
                        preacher_name=document.preacher_name,
                        folder_path=str(rev_dir),
                        language=document.language,
                        source_hash=document.source_hash,
                        chunk_count=existing_chunks,
                        indexed_at=self._clock(),
                    ),
                )
                skipped_count += 1
                self._emit(
                    "index_progress",
                    {
                        "current": idx,
                        "total": total,
                        "percent": int((idx / total) * 100),
                        "video_title": document.video_title,
                        "stage": "Transcrição já indexada e atualizada (sem alterações).",
                    },
                )
                continue

            if self._embedding_provider is None:
                self._emit(
                    "index_progress",
                    {
                        "current": idx,
                        "total": total,
                        "percent": base_pct + max(1, int(10 / total)),
                        "video_title": document.video_title,
                        "stage": f"Carregando modelo local de embeddings ({self._embedding_model})…",
                    },
                )
            provider = self._get_or_load_embedding_provider()
            token_counter = self._make_token_counter(provider)

            def _on_batch(batch_num: int, seg_start: int, seg_end: int, seg_total: int) -> None:
                ratio = min(0.65, 0.15 + 0.5 * (seg_end / max(1, seg_total)))
                pct = min(99, int(((idx - 1 + ratio) / total) * 100))
                self._emit(
                    "index_progress",
                    {
                        "current": idx,
                        "total": total,
                        "percent": pct,
                        "video_title": document.video_title,
                        "stage": (
                            f"Segmentando argumentos via agy (lote {batch_num}: "
                            f"s{seg_start}..s{seg_end} de {seg_total})…"
                        ),
                    },
                )

            if mode == "llm_contextual":
                chunking_service = SermonChunkingService.with_agy(
                    cache_dir=cache_dir,
                    token_counter=token_counter,
                    clock=self._clock,
                    agy_executable=self._agy_executable,
                    model=DEFAULT_CHUNKING_AGY_MODEL,
                    agy_runner=self._chunking_agy_runner,
                    cancel_event=self._stop,
                    on_batch_progress=_on_batch,
                )
            else:
                self._emit(
                    "index_progress",
                    {
                        "current": idx,
                        "total": total,
                        "percent": min(99, int(((idx - 0.5) / total) * 100)),
                        "video_title": document.video_title,
                        "stage": "Montando trechos no modo determinístico local…",
                    },
                )
                chunking_service = SermonChunkingService(
                    token_counter=token_counter,
                    clock=self._clock,
                )

            options = adapt_chunking_options_for_provider(
                ChunkingOptions(mode=mode, index_version=self._index_version),
                provider,
            )
            drafts = chunking_service.build_chunks(document, options)
            if self._stop.is_set():
                raise RagOperationCancelled("Indexação cancelada.")

            self._emit(
                "index_progress",
                {
                    "current": idx,
                    "total": total,
                    "percent": min(99, int(((idx - 0.25) / total) * 100)),
                    "video_title": document.video_title,
                    "stage": f"Calculando vetores 768D ({len(drafts)} trechos) e gravando no LanceDB…",
                },
            )

            with self._repo_lock:
                indexer = SermonVideoIndexer(
                    repository=self._repository,
                    embedding_provider=provider,
                    chunking_service=chunking_service,
                    transcript_source=self._transcript_source,
                )
                res = indexer.index_chunk_drafts(
                    clean_id,
                    drafts,
                    force=True,
                    cancel_event=self._stop,
                )
                self._registry.upsert_record(
                    self._index_version,
                    IndexedSourceRecord(
                        video_id=clean_id,
                        video_title=document.video_title,
                        preacher_name=document.preacher_name,
                        folder_path=str(rev_dir),
                        language=document.language,
                        source_hash=document.source_hash,
                        chunk_count=res.chunk_count,
                        indexed_at=self._clock(),
                    ),
                )

            indexed_count += 1
            chunks_indexed += res.chunk_count
            self._emit(
                "index_progress",
                {
                    "current": idx,
                    "total": total,
                    "percent": int((idx / total) * 100),
                    "video_title": document.video_title,
                    "stage": f"Concluído ({res.chunk_count} trechos indexados).",
                },
            )

        self._emit(
            "index_complete",
            {
                "indexed": indexed_count,
                "skipped": skipped_count,
                "total_discovered": total,
                "chunks_indexed": chunks_indexed,
                "state": self.build_state_snapshot(),
            },
        )

    def _retrieve_hits(
        self,
        text: str,
        *,
        mode: SearchMode,
        top_k: int,
        filters: SearchFilters | None,
    ) -> Any:
        provider: EmbeddingProvider | None = None
        if mode != "lexical_bm25":
            provider = self._get_or_load_embedding_provider(status_event="search_status")

        if self._stop.is_set():
            raise RagOperationCancelled("Busca cancelada.")

        self._emit("search_status", "Consultando índice híbrido local (LanceDB)…")
        with self._repo_lock:
            search_service = SermonSearchService(
                repository=self._repository,
                embedding_provider=provider,
            )
            query = SearchQuery(
                text=text,
                mode=mode,
                top_k=top_k,
                candidate_pool_size=max(20, top_k * 3),
                filters=filters,
            )
            retrieval = search_service.retrieve_query(query)

        if self._stop.is_set():
            raise RagOperationCancelled("Busca cancelada.")
        return retrieval, provider

    def _handle_search(self, request: Mapping[str, Any]) -> None:
        raw_query = request.get("query")
        if not isinstance(raw_query, str) or not raw_query.strip():
            raise ValueError("Digite palavras, tema ou referência bíblica para pesquisar.")
        mode = _validate_search_mode(request.get("mode"))
        top_k = _validate_top_k(request.get("top_k"))
        filters = _parse_search_filters(request.get("filters"))

        retrieval, _ = self._retrieve_hits(
            raw_query.strip(),
            mode=mode,
            top_k=top_k,
            filters=filters,
        )
        latency = SearchLatency(
            embedding_ms=round(retrieval.embedding_ms, 3),
            search_ms=round(retrieval.search_ms, 3),
            synthesis_ms=0.0,
            total_ms=round(retrieval.total_ms, 3),
        )
        self._emit(
            "search_complete",
            {
                "query": raw_query.strip(),
                "mode": mode,
                "hits": [h.to_dict() for h in retrieval.hits],
                "latency_ms": latency.to_dict(),
            },
        )

    def _handle_ask(self, request: Mapping[str, Any]) -> None:
        import time

        raw_question = request.get("question")
        if not isinstance(raw_question, str) or not raw_question.strip():
            raise ValueError("Digite uma pergunta sobre o acervo indexado.")
        mode = _validate_search_mode(request.get("mode"))
        top_k = _validate_top_k(request.get("top_k"))
        filters = _parse_search_filters(request.get("filters"))

        overall_started = time.perf_counter()
        retrieval, provider = self._retrieve_hits(
            raw_question.strip(),
            mode=mode,
            top_k=top_k,
            filters=filters,
        )
        if retrieval.hits:
            self._emit(
                "search_status",
                "Gerando síntese estrita sobre os trechos originais e validando citações…",
            )

        token_counter = (
            self._make_token_counter(provider)
            if provider is not None
            else estimate_subword_tokens
        )
        with self._repo_lock:
            search_service = SermonSearchService(
                repository=self._repository,
                embedding_provider=provider,
            )
            qa_service = SermonQaService(
                search_service=search_service,
                synthesis_provider=self._make_synthesis_provider(),
                token_counter=token_counter,
            )
            answer = qa_service.answer_from_retrieval(
                raw_question.strip(),
                retrieval,
                overall_started_perf=overall_started,
                cancel_event=self._stop,
            )

        if self._stop.is_set():
            raise RagOperationCancelled("Consulta cancelada.")

        self._emit(
            "ask_complete",
            {
                "question": raw_question.strip(),
                "mode": mode,
                "answer": answer.to_dict(),
                "hits": [h.to_dict() for h in retrieval.hits],
            },
        )

    def close(self) -> None:
        self._stop.set()
        if self._thread is not None:
            self._thread.join(timeout=5.0)


def main() -> None:
    out_lock = threading.Lock()
    session_ref: list[RagBridgeSession] = []

    def emit(event: str, value: Any) -> None:
        with out_lock:
            try:
                print(
                    json.dumps({"event": event, "value": value}, ensure_ascii=False),
                    flush=True,
                )
            except BrokenPipeError:
                if session_ref:
                    session_ref[0].close()
                sys.stdout = open(os.devnull, "w", encoding="utf-8")

    data_dir = os.environ.get(
        "TBS_RAG_DATA_DIR",
        str(Path.home() / ".local/share/org.thebiblesystem.app/sermon-rag"),
    )
    index_version = os.environ.get("TBS_RAG_INDEX_VERSION", DEFAULT_DESKTOP_INDEX_VERSION)
    embedding_model = os.environ.get("TBS_RAG_EMBEDDING_MODEL", DEFAULT_EMBEDDING_MODEL)
    local_files_only = os.environ.get("TBS_RAG_LOCAL_FILES_ONLY", "").strip() in (
        "1",
        "true",
        "yes",
    )
    agy_executable = os.environ.get("TBS_RAG_AGY_BIN", "agy")

    try:
        session = RagBridgeSession(
            emit,
            data_dir=data_dir,
            index_version=index_version,
            embedding_model=embedding_model,
            local_files_only=local_files_only,
            agy_executable=agy_executable,
        )
    except Exception as err:  # noqa: BLE001
        emit("error", f"Não foi possível abrir o índice local de pregações: {err}")
        return

    session_ref.append(session)
    emit("ready", session.build_state_snapshot())

    try:
        for line in sys.stdin:
            stripped = line.strip()
            if not stripped:
                continue
            try:
                request = json.loads(stripped)
                if not isinstance(request, dict):
                    raise ValueError("Solicitação inválida para o serviço de busca.")
                session.start(request)
            except Exception as err:  # noqa: BLE001
                emit("error", str(err))
    finally:
        session.close()


if __name__ == "__main__":
    main()
