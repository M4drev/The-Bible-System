"""Fusão de rankings por RRF, deduplicação de overlap entre vizinhos e serviço de recuperação híbrida."""

from __future__ import annotations

from dataclasses import dataclass, replace
import math
import time
from typing import Any, Sequence

from .contracts import (
    EMBEDDING_DIMENSION,
    SearchHit,
    SearchMode,
)
from .ports import (
    EmbeddingProvider,
    SearchFilters,
    SearchQuery,
    SearchRepository,
)

DEFAULT_RRF_K = 60
TIME_OVERLAP_EPSILON_SEC = 1e-3


def _validate_max_overlap_ratio(max_overlap_ratio: float) -> float:
    if (
        isinstance(max_overlap_ratio, bool)
        or not isinstance(max_overlap_ratio, (int, float))
        or not math.isfinite(max_overlap_ratio)
        or max_overlap_ratio < 0.0
        or max_overlap_ratio >= 1.0
    ):
        raise ValueError("max_overlap_ratio deve ser número finito no intervalo [0.0, 1.0).")
    return float(max_overlap_ratio)


def compute_chunk_overlap_ratio(first: SearchHit, second: SearchHit) -> float:
    """Calcula a razão de contenção (0.0..1.0) por segmentos e tempo entre dois hits do mesmo vídeo.

    Vídeos distintos sempre retornam `0.0` (mesmo que ambos contenham `s1`). Legendas adjacentes que
    apenas encostam na fronteira (`end_sec == next.start_sec`, diferença <= 1 ms) sem compartilhar
    `segment_ids` também retornam `0.0`.
    """
    if not isinstance(first, SearchHit) or not isinstance(second, SearchHit):
        raise TypeError("compute_chunk_overlap_ratio exige instâncias de SearchHit.")

    if first.chunk_id == second.chunk_id:
        return 1.0
    if first.video_id != second.video_id:
        return 0.0

    segs_a = set(first.segment_ids)
    segs_b = set(second.segment_ids)
    shared_segs = len(segs_a & segs_b)
    min_segs = min(len(segs_a), len(segs_b))
    seg_ratio = (shared_segs / min_segs) if min_segs > 0 else 0.0

    inter_sec = min(first.end_sec, second.end_sec) - max(first.start_sec, second.start_sec)
    if inter_sec <= TIME_OVERLAP_EPSILON_SEC:
        time_ratio = 0.0
    else:
        min_dur = min(first.end_sec - first.start_sec, second.end_sec - second.start_sec)
        time_ratio = min(1.0, inter_sec / min_dur) if min_dur > 0.0 else 0.0

    return max(seg_ratio, time_ratio)


def chunks_overlap(
    first: SearchHit,
    second: SearchHit,
    *,
    max_overlap_ratio: float = 0.0,
) -> bool:
    """Indica se dois `SearchHit`s representam o mesmo chunk ou vizinhos sobrepostos pelo overlap."""
    threshold = _validate_max_overlap_ratio(max_overlap_ratio)
    if not isinstance(first, SearchHit) or not isinstance(second, SearchHit):
        raise TypeError("chunks_overlap exige instâncias de SearchHit.")
    if first.chunk_id == second.chunk_id:
        return True
    return compute_chunk_overlap_ratio(first, second) > threshold


def deduplicate_overlapping_hits(
    hits: Sequence[SearchHit],
    *,
    top_k: int | None = None,
    max_overlap_ratio: float = 0.0,
) -> tuple[SearchHit, ...]:
    """Aplica Non-Maximum Suppression (NMS) guloso preservando o hit melhor ranqueado e suprimindo vizinhos sobrepostos."""
    if not isinstance(hits, (list, tuple)):
        raise ValueError("hits deve ser sequência de SearchHit.")
    threshold = _validate_max_overlap_ratio(max_overlap_ratio)
    if top_k is not None and (isinstance(top_k, bool) or not isinstance(top_k, int) or top_k < 1):
        raise ValueError("top_k deve ser inteiro >= 1 quando informado.")

    selected: list[SearchHit] = []
    for pos, candidate in enumerate(hits):
        if not isinstance(candidate, SearchHit):
            raise TypeError(f"Item #{pos} em deduplicate_overlapping_hits não é SearchHit.")
        if any(
            chunks_overlap(candidate, kept, max_overlap_ratio=threshold)
            for kept in selected
        ):
            continue
        selected.append(candidate)
        if top_k is not None and len(selected) >= top_k:
            break

    return tuple(selected)


def _rrf_sort_key(hit: SearchHit) -> tuple[Any, ...]:
    routes_matched = (1 if hit.lexical_rank is not None else 0) + (
        1 if hit.vector_rank is not None else 0
    )
    ranks = [r for r in (hit.lexical_rank, hit.vector_rank) if r is not None]
    best_rank = min(ranks)
    lex_rank_tie = hit.lexical_rank if hit.lexical_rank is not None else math.inf
    vec_score_tie = -(hit.vector_score if hit.vector_score is not None else -math.inf)
    lex_score_tie = -(hit.lexical_score if hit.lexical_score is not None else -math.inf)
    return (
        -round(hit.score, 12),
        -routes_matched,
        best_rank,
        lex_rank_tie,
        vec_score_tie,
        lex_score_tie,
        hit.video_id,
        hit.start_sec,
        hit.chunk_id,
    )


def fuse_rankings_rrf(
    lexical_hits: Sequence[SearchHit],
    vector_hits: Sequence[SearchHit],
    *,
    rrf_k: int = DEFAULT_RRF_K,
) -> tuple[SearchHit, ...]:
    """Funde listas de candidatos BM25 e vetoriais via Reciprocal Rank Fusion (RRF) determinístico."""
    if isinstance(rrf_k, bool) or not isinstance(rrf_k, int) or rrf_k < 1:
        raise ValueError("rrf_k deve ser inteiro >= 1.")
    if not isinstance(lexical_hits, (list, tuple)) or not isinstance(vector_hits, (list, tuple)):
        raise ValueError("lexical_hits e vector_hits devem ser sequências de SearchHit.")

    lex_by_id: dict[str, tuple[int, SearchHit]] = {}
    for pos, hit in enumerate(lexical_hits, 1):
        if not isinstance(hit, SearchHit):
            raise TypeError(f"Item #{pos - 1} em lexical_hits não é SearchHit.")
        if hit.chunk_id in lex_by_id:
            raise ValueError(f"chunk_id duplicado em lexical_hits: '{hit.chunk_id}'.")
        rank = hit.lexical_rank if hit.lexical_rank is not None else pos
        lex_by_id[hit.chunk_id] = (rank, hit)

    vec_by_id: dict[str, tuple[int, SearchHit]] = {}
    for pos, hit in enumerate(vector_hits, 1):
        if not isinstance(hit, SearchHit):
            raise TypeError(f"Item #{pos - 1} em vector_hits não é SearchHit.")
        if hit.chunk_id in vec_by_id:
            raise ValueError(f"chunk_id duplicado em vector_hits: '{hit.chunk_id}'.")
        rank = hit.vector_rank if hit.vector_rank is not None else pos
        vec_by_id[hit.chunk_id] = (rank, hit)

    all_chunk_ids: list[str] = []
    seen_ids: set[str] = set()
    for cid in (*lex_by_id.keys(), *vec_by_id.keys()):
        if cid not in seen_ids:
            seen_ids.add(cid)
            all_chunk_ids.append(cid)

    fused: list[SearchHit] = []
    for cid in all_chunk_ids:
        lex_entry = lex_by_id.get(cid)
        vec_entry = vec_by_id.get(cid)

        rrf_score = 0.0
        lex_rank: int | None = None
        vec_rank: int | None = None
        lex_score: float | None = None
        vec_score: float | None = None

        if lex_entry is not None:
            lex_rank, lex_hit = lex_entry
            rrf_score += 1.0 / (rrf_k + lex_rank)
            lex_score = lex_hit.lexical_score if lex_hit.lexical_score is not None else lex_hit.score
        else:
            lex_hit = None

        if vec_entry is not None:
            vec_rank, vec_hit = vec_entry
            rrf_score += 1.0 / (rrf_k + vec_rank)
            vec_score = vec_hit.vector_score if vec_hit.vector_score is not None else vec_hit.score
        else:
            vec_hit = None

        if lex_hit is not None and vec_hit is not None and lex_hit.video_id != vec_hit.video_id:
            raise ValueError(
                f"Inconsistência de proveniência para chunk_id='{cid}': "
                f"video_id='{lex_hit.video_id}' (léxico) vs '{vec_hit.video_id}' (vetorial)."
            )

        base = lex_hit if lex_hit is not None else vec_hit
        assert base is not None

        fused.append(
            SearchHit(
                chunk_id=base.chunk_id,
                video_id=base.video_id,
                video_title=base.video_title,
                preacher_name=base.preacher_name,
                segment_ids=base.segment_ids,
                start_sec=base.start_sec,
                end_sec=base.end_sec,
                language=base.language,
                topic=base.topic,
                bible_references=base.bible_references,
                text_original=base.text_original,
                score=rrf_score,
                lexical_rank=lex_rank,
                vector_rank=vec_rank,
                lexical_score=lex_score,
                vector_score=vec_score,
            )
        )

    fused.sort(key=_rrf_sort_key)
    return tuple(fused)


@dataclass(frozen=True)
class RetrievalResult:
    hits: tuple[SearchHit, ...]
    mode: SearchMode
    embedding_ms: float
    search_ms: float
    total_ms: float

    def __post_init__(self) -> None:
        if self.mode not in ("hybrid_rrf", "lexical_bm25", "vector"):
            raise ValueError(f"SearchMode inválido em RetrievalResult: '{self.mode}'.")
        if not isinstance(self.hits, (list, tuple)):
            raise ValueError("hits deve ser sequência de SearchHit.")
        normalized_hits = tuple(self.hits)
        for pos, item in enumerate(normalized_hits):
            if not isinstance(item, SearchHit):
                raise TypeError(f"Item #{pos} em RetrievalResult.hits não é SearchHit.")
        object.__setattr__(self, "hits", normalized_hits)
        for field_name in ("embedding_ms", "search_ms", "total_ms"):
            val = getattr(self, field_name)
            if isinstance(val, bool) or not isinstance(val, (int, float)) or not math.isfinite(val) or val < 0.0:
                raise ValueError(f"{field_name} deve ser número finito >= 0.")
            object.__setattr__(self, field_name, float(val))


class SermonSearchService:
    """Orquestrador local de recuperação (`lexical_bm25`, `vector` e `hybrid_rrf`) com telemetria separada."""

    def __init__(
        self,
        *,
        repository: SearchRepository,
        embedding_provider: EmbeddingProvider | None = None,
    ) -> None:
        if embedding_provider is not None:
            if embedding_provider.dimension != EMBEDDING_DIMENSION:
                raise ValueError(
                    f"EmbeddingProvider deve operar em {EMBEDDING_DIMENSION}D, obtido {embedding_provider.dimension}D."
                )
            repo_model = getattr(repository, "embedding_model", None)
            if repo_model is not None and repo_model != embedding_provider.model_id:
                from .repository import IndexCompatibilityError

                raise IndexCompatibilityError(
                    f"Repositório configurado para '{repo_model}', mas provedor de embeddings é '{embedding_provider.model_id}'."
                )

        self._repository = repository
        self._embedding_provider = embedding_provider

    @property
    def repository(self) -> SearchRepository:
        return self._repository

    @property
    def embedding_provider(self) -> EmbeddingProvider | None:
        return self._embedding_provider

    def retrieve_query(self, query: SearchQuery) -> RetrievalResult:
        if not isinstance(query, SearchQuery):
            raise TypeError("query deve ser instância de SearchQuery.")
        if not isinstance(query.text, str) or not query.text.strip():
            raise ValueError("SearchQuery.text deve ser texto não vazio.")
        if query.mode not in ("hybrid_rrf", "lexical_bm25", "vector"):
            raise ValueError(f"SearchMode inválido: '{query.mode}'.")

        started = time.perf_counter()
        embedding_ms = 0.0
        effective_query = query

        if query.mode == "lexical_bm25":
            if query.query_embedding is not None:
                effective_query = replace(query, query_embedding=None)
        else:
            if query.query_embedding is None:
                if self._embedding_provider is None:
                    raise ValueError(
                        f"Modo '{query.mode}' exige query_embedding explícito ou embedding_provider configurado."
                    )
                t_emb = time.perf_counter()
                vec = self._embedding_provider.embed_query(query.text)
                embedding_ms = (time.perf_counter() - t_emb) * 1000.0
                effective_query = replace(query, query_embedding=tuple(float(v) for v in vec))

        t_search = time.perf_counter()
        hits = tuple(self._repository.search(effective_query))
        search_ms = (time.perf_counter() - t_search) * 1000.0
        total_ms = (time.perf_counter() - started) * 1000.0

        return RetrievalResult(
            hits=hits,
            mode=query.mode,
            embedding_ms=embedding_ms,
            search_ms=search_ms,
            total_ms=total_ms,
        )

    def retrieve(
        self,
        text: str,
        *,
        mode: SearchMode = "hybrid_rrf",
        top_k: int = 6,
        candidate_pool_size: int = 20,
        filters: SearchFilters | None = None,
        query_embedding: Sequence[float] | None = None,
    ) -> RetrievalResult:
        resolved_vec = tuple(float(v) for v in query_embedding) if query_embedding is not None else None
        query = SearchQuery(
            text=text,
            mode=mode,
            top_k=top_k,
            candidate_pool_size=candidate_pool_size,
            query_embedding=resolved_vec,
            filters=filters,
        )
        return self.retrieve_query(query)

    def search(self, query: SearchQuery) -> tuple[SearchHit, ...]:
        return self.retrieve_query(query).hits
