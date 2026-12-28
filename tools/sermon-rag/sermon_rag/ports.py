"""Interfaces lógicas (Protocols) do worker RAG de pregações (PRD Seção 6)."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Literal, Protocol, Sequence

from .contracts import (
    Answer,
    Chunk,
    ChunkDraft,
    ChunkingMode,
    RawSynthesisOutput,
    SearchHit,
    SearchMode,
    TokenUsage,
    TranscriptDocument,
)


class TranscriptSource(Protocol):
    def load_from_extraction_folder(self, folder_path: Path) -> TranscriptDocument: ...


@dataclass(frozen=True)
class ChunkingOptions:
    mode: ChunkingMode
    index_version: str
    target_min_tokens: int = 300
    target_max_tokens: int = 500
    overlap_min_tokens: int = 30
    overlap_max_tokens: int = 60
    hard_token_ceiling: int = 1800


class ChunkingService(Protocol):
    def build_chunks(
        self, document: TranscriptDocument, options: ChunkingOptions
    ) -> Sequence[ChunkDraft]: ...


class EmbeddingProvider(Protocol):
    @property
    def model_id(self) -> str: ...

    @property
    def dimension(self) -> int: ...

    @property
    def max_tokens(self) -> int: ...

    def embed_documents(self, texts: Sequence[str]) -> Sequence[tuple[float, ...]]: ...

    def embed_query(self, query: str) -> tuple[float, ...]: ...


@dataclass(frozen=True)
class SearchFilters:
    video_ids: tuple[str, ...] | None = None
    preacher_names: tuple[str, ...] | None = None
    book_id: str | None = None
    chapter: int | None = None


@dataclass(frozen=True)
class SearchQuery:
    text: str
    mode: SearchMode
    top_k: int = 6
    candidate_pool_size: int = 20
    query_embedding: tuple[float, ...] | None = None
    filters: SearchFilters | None = None


class SearchRepository(Protocol):
    @property
    def index_version(self) -> str: ...

    def get_video_source_hash(self, video_id: str) -> str | None: ...

    def upsert_video_chunks(self, video_id: str, chunks: Sequence[Chunk]) -> None: ...

    def remove_video(self, video_id: str) -> None: ...

    def search(self, query: SearchQuery) -> Sequence[SearchHit]: ...

    def get_chunks_by_ids(self, chunk_ids: Sequence[str]) -> Sequence[SearchHit]: ...


@dataclass(frozen=True)
class SynthesisEvidence:
    chunk_id: str
    video_id: str
    video_title: str
    preacher_name: str
    start_sec: float
    end_sec: float
    text_original: str


@dataclass(frozen=True)
class SynthesisRequest:
    question: str
    evidence: tuple[SynthesisEvidence, ...]
    correction_feedback: str | None = None


@dataclass(frozen=True)
class RawSynthesisResult:
    output: RawSynthesisOutput
    usage: TokenUsage | None
    duration_ms: float


class SynthesisProvider(Protocol):
    @property
    def provider_id(self) -> Literal["antigravity", "codex"]: ...

    def synthesize(self, request: SynthesisRequest) -> RawSynthesisResult: ...


@dataclass(frozen=True)
class CitationValidationResult:
    ok: bool
    answer: Answer | None = None
    errors: tuple[str, ...] = ()


class CitationValidator(Protocol):
    def validate(
        self, raw: RawSynthesisOutput, allowed_hits: Sequence[SearchHit]
    ) -> CitationValidationResult: ...


EvaluationScenario = Literal[
    "A_bm25",
    "B_vector_768d",
    "C_hybrid_rrf",
    "D_hybrid_no_context",
    "D_hybrid_with_context",
]


@dataclass(frozen=True)
class ExpectedSpan:
    video_id: str
    start_sec: float
    end_sec: float


@dataclass(frozen=True)
class EvaluationQuestion:
    id: str
    question: str
    category: Literal[
        "literal",
        "paraphrase",
        "implicit_theme",
        "bible_reference",
        "caption_noise",
        "unanswerable",
    ]
    expected_spans: tuple[ExpectedSpan, ...]
    should_refuse: bool


@dataclass(frozen=True)
class EvaluationMetrics:
    recall_at_5: float
    recall_at_10: float
    mrr_at_10: float
    citation_precision: float
    refusal_accuracy: float
    latency_p50_ms: float
    latency_p95_ms: float
    avg_query_tokens: float
    peak_ram_mb: float


@dataclass(frozen=True)
class EvaluationReport:
    scenario: EvaluationScenario
    index_version: str
    embedding_model: str
    question_count: int
    metrics: EvaluationMetrics
    generated_at: str


class EvaluationRunner(Protocol):
    def evaluate(
        self, questions: Sequence[EvaluationQuestion], scenario: EvaluationScenario
    ) -> EvaluationReport: ...
