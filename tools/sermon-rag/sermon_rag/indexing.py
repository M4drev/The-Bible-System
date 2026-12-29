"""Orquestração incremental e idempotente de embeddings 768D e persistência por video_id."""

from __future__ import annotations

from dataclasses import dataclass, replace
import inspect
from pathlib import Path
import threading
import time
from typing import Literal, Sequence

from .agy_client import RagOperationCancelled
from .contracts import (
    EMBEDDING_DIMENSION,
    Chunk,
    ChunkDraft,
    TranscriptDocument,
)
from .ingestion import LocalExtractionTranscriptSource
from .ports import (
    ChunkingOptions,
    ChunkingService,
    EmbeddingProvider,
    SearchRepository,
    TranscriptSource,
)
from .repository import IndexCompatibilityError, validate_safe_identifier


@dataclass(frozen=True)
class VideoIndexingResult:
    video_id: str
    source_hash: str
    index_version: str
    embedding_model: str
    status: Literal["indexed", "skipped_up_to_date"]
    chunk_count: int
    embedding_ms: float
    persist_ms: float
    total_ms: float


def adapt_chunking_options_for_provider(
    options: ChunkingOptions,
    provider: EmbeddingProvider,
    *,
    safety_margin_tokens: int = 32,
) -> ChunkingOptions:
    """Ajusta hard_token_ceiling (e faixa-alvo se necessário) à janela real do modelo (ex.: 2048 vs 512)."""
    if safety_margin_tokens < 0 or safety_margin_tokens >= provider.max_tokens:
        raise ValueError("safety_margin_tokens inválido para a janela do provedor.")
    safe_ceiling = provider.max_tokens - safety_margin_tokens
    if options.hard_token_ceiling <= safe_ceiling:
        return options
    new_target_max = min(options.target_max_tokens, max(1, safe_ceiling - options.overlap_max_tokens))
    new_target_min = min(options.target_min_tokens, new_target_max)
    return replace(
        options,
        target_min_tokens=new_target_min,
        target_max_tokens=new_target_max,
        hard_token_ceiling=safe_ceiling,
    )


def embed_chunk_drafts(
    drafts: Sequence[ChunkDraft],
    provider: EmbeddingProvider,
    *,
    cancel_event: threading.Event | None = None,
) -> tuple[Chunk, ...]:
    """Gera vetores 768D para `ChunkDraft`s e retorna `Chunk`s imutáveis validados."""
    if cancel_event is not None and cancel_event.is_set():
        raise RagOperationCancelled("Indexação cancelada antes dos embeddings.")
    if not isinstance(drafts, (list, tuple)) or not drafts:
        raise ValueError("embed_chunk_drafts exige sequência não vazia de ChunkDraft.")
    for idx, draft in enumerate(drafts):
        if not isinstance(draft, ChunkDraft):
            raise TypeError(f"Item #{idx} não é instância de ChunkDraft.")

    if provider.dimension != EMBEDDING_DIMENSION:
        raise ValueError(
            f"Provedor '{provider.model_id}' retornou dimensão {provider.dimension}, esperado {EMBEDDING_DIMENSION}."
        )

    texts = [draft.text_embedding for draft in drafts]
    params = inspect.signature(provider.embed_documents).parameters
    if cancel_event is not None and "cancel_event" in params:
        vectors = provider.embed_documents(texts, cancel_event=cancel_event)  # type: ignore[call-arg]
    else:
        vectors = provider.embed_documents(texts)
    if cancel_event is not None and cancel_event.is_set():
        raise RagOperationCancelled("Indexação cancelada após os embeddings.")
    if len(vectors) != len(drafts):
        raise RuntimeError(
            f"Quantidade de vetores gerados ({len(vectors)}) diverge da quantidade de chunks ({len(drafts)})."
        )

    chunks: list[Chunk] = []
    for draft, vec in zip(drafts, vectors, strict=True):
        chunks.append(
            Chunk(
                video_id=draft.video_id,
                video_title=draft.video_title,
                preacher_name=draft.preacher_name,
                chunk_id=draft.chunk_id,
                segment_ids=draft.segment_ids,
                start_sec=draft.start_sec,
                end_sec=draft.end_sec,
                language=draft.language,
                topic=draft.topic,
                bible_references=draft.bible_references,
                text_original=draft.text_original,
                text_clean=draft.text_clean,
                context_description=draft.context_description,
                text_search=draft.text_search,
                text_embedding=draft.text_embedding,
                source_hash=draft.source_hash,
                index_version=draft.index_version,
                created_at=draft.created_at,
                embedding=tuple(vec),
                embedding_model=provider.model_id,
                embedding_dim=provider.dimension,
            )
        )
    return tuple(chunks)


class SermonVideoIndexer:
    """Indexador incremental por video_id com checagem de source_hash e upsert atômico."""

    def __init__(
        self,
        *,
        repository: SearchRepository,
        embedding_provider: EmbeddingProvider,
        chunking_service: ChunkingService | None = None,
        transcript_source: TranscriptSource | None = None,
    ) -> None:
        if embedding_provider.dimension != EMBEDDING_DIMENSION:
            raise ValueError(
                f"EmbeddingProvider deve operar em {EMBEDDING_DIMENSION}D, obtido {embedding_provider.dimension}D."
            )
        repo_model = getattr(repository, "embedding_model", None)
        if repo_model is not None and repo_model != embedding_provider.model_id:
            raise IndexCompatibilityError(
                f"Repositório configurado para '{repo_model}', mas provedor de embeddings é '{embedding_provider.model_id}'."
            )

        self._repository = repository
        self._embedding_provider = embedding_provider
        self._chunking_service = chunking_service
        self._transcript_source: TranscriptSource = (
            transcript_source if transcript_source is not None else LocalExtractionTranscriptSource()
        )

    @property
    def repository(self) -> SearchRepository:
        return self._repository

    @property
    def embedding_provider(self) -> EmbeddingProvider:
        return self._embedding_provider

    def is_video_up_to_date(self, video_id: str, source_hash: str) -> bool:
        clean_id = validate_safe_identifier(video_id, "video_id")
        stored_hash = self._repository.get_video_source_hash(clean_id)
        return stored_hash is not None and stored_hash == source_hash

    def index_chunk_drafts(
        self,
        video_id: str,
        drafts: Sequence[ChunkDraft],
        *,
        force: bool = False,
        cancel_event: threading.Event | None = None,
    ) -> VideoIndexingResult:
        if cancel_event is not None and cancel_event.is_set():
            raise RagOperationCancelled("Indexação cancelada.")
        started = time.perf_counter()
        clean_id = validate_safe_identifier(video_id, "video_id")
        if not isinstance(drafts, (list, tuple)) or not drafts:
            raise ValueError("index_chunk_drafts exige ao menos um ChunkDraft.")

        first_hash = drafts[0].source_hash
        for pos, draft in enumerate(drafts):
            if not isinstance(draft, ChunkDraft):
                raise TypeError(f"Item #{pos} em index_chunk_drafts não é ChunkDraft.")
            if draft.video_id != clean_id:
                raise ValueError(
                    f"ChunkDraft '{draft.chunk_id}' pertence a '{draft.video_id}', esperado '{clean_id}'."
                )
            if draft.index_version != self._repository.index_version:
                raise IndexCompatibilityError(
                    f"ChunkDraft '{draft.chunk_id}' possui index_version='{draft.index_version}', "
                    f"esperado '{self._repository.index_version}'."
                )
            if draft.source_hash != first_hash:
                raise ValueError("Todos os ChunkDrafts do vídeo devem compartilhar o mesmo source_hash.")

        if not force and self.is_video_up_to_date(clean_id, first_hash):
            count_fn = getattr(self._repository, "count_chunks", None)
            existing_count = int(count_fn(clean_id)) if callable(count_fn) else len(drafts)
            elapsed_ms = (time.perf_counter() - started) * 1000.0
            return VideoIndexingResult(
                video_id=clean_id,
                source_hash=first_hash,
                index_version=self._repository.index_version,
                embedding_model=self._embedding_provider.model_id,
                status="skipped_up_to_date",
                chunk_count=existing_count,
                embedding_ms=0.0,
                persist_ms=0.0,
                total_ms=elapsed_ms,
            )

        t_emb = time.perf_counter()
        chunks = embed_chunk_drafts(drafts, self._embedding_provider, cancel_event=cancel_event)
        embedding_ms = (time.perf_counter() - t_emb) * 1000.0

        if cancel_event is not None and cancel_event.is_set():
            raise RagOperationCancelled("Indexação cancelada antes da gravação no LanceDB.")

        t_db = time.perf_counter()
        self._repository.upsert_video_chunks(clean_id, chunks)
        persist_ms = (time.perf_counter() - t_db) * 1000.0

        total_ms = (time.perf_counter() - started) * 1000.0
        return VideoIndexingResult(
            video_id=clean_id,
            source_hash=first_hash,
            index_version=self._repository.index_version,
            embedding_model=self._embedding_provider.model_id,
            status="indexed",
            chunk_count=len(chunks),
            embedding_ms=embedding_ms,
            persist_ms=persist_ms,
            total_ms=total_ms,
        )

    def index_document(
        self,
        document: TranscriptDocument,
        options: ChunkingOptions,
        *,
        force: bool = False,
        cancel_event: threading.Event | None = None,
    ) -> VideoIndexingResult:
        if cancel_event is not None and cancel_event.is_set():
            raise RagOperationCancelled("Indexação cancelada.")
        started = time.perf_counter()
        clean_id = validate_safe_identifier(document.video_id, "video_id")
        if options.index_version != self._repository.index_version:
            raise IndexCompatibilityError(
                f"ChunkingOptions.index_version='{options.index_version}' diverge do repositório "
                f"('{self._repository.index_version}')."
            )
        if options.hard_token_ceiling > self._embedding_provider.max_tokens:
            raise ValueError(
                f"ChunkingOptions.hard_token_ceiling={options.hard_token_ceiling} excede a janela máxima "
                f"de {self._embedding_provider.max_tokens} tokens do modelo '{self._embedding_provider.model_id}'."
            )

        if not force and self.is_video_up_to_date(clean_id, document.source_hash):
            count_fn = getattr(self._repository, "count_chunks", None)
            existing_count = int(count_fn(clean_id)) if callable(count_fn) else 0
            total_ms = (time.perf_counter() - started) * 1000.0
            return VideoIndexingResult(
                video_id=clean_id,
                source_hash=document.source_hash,
                index_version=self._repository.index_version,
                embedding_model=self._embedding_provider.model_id,
                status="skipped_up_to_date",
                chunk_count=existing_count,
                embedding_ms=0.0,
                persist_ms=0.0,
                total_ms=total_ms,
            )

        if self._chunking_service is None:
            raise RuntimeError(
                "SermonVideoIndexer requer chunking_service configurado para indexar um TranscriptDocument."
            )

        drafts = self._chunking_service.build_chunks(document, options)
        if cancel_event is not None and cancel_event.is_set():
            raise RagOperationCancelled("Indexação cancelada após a montagem de chunks.")
        res = self.index_chunk_drafts(clean_id, drafts, force=True, cancel_event=cancel_event)
        total_ms = (time.perf_counter() - started) * 1000.0
        return replace(res, total_ms=total_ms)

    def index_extraction_folder(
        self,
        folder_path: Path | str,
        options: ChunkingOptions,
        *,
        force: bool = False,
        cancel_event: threading.Event | None = None,
    ) -> VideoIndexingResult:
        if cancel_event is not None and cancel_event.is_set():
            raise RagOperationCancelled("Indexação cancelada.")
        document = self._transcript_source.load_from_extraction_folder(Path(folder_path))
        return self.index_document(
            document,
            options,
            force=force,
            cancel_event=cancel_event,
        )
