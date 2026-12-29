"""Contratos de domínio e validação estrita de fronteira para o pipeline RAG de pregações."""

from __future__ import annotations

from dataclasses import dataclass
import json
import math
from pathlib import Path
import re
from typing import Any, Literal

EMBEDDING_DIMENSION = 768
DEFAULT_EMBEDDING_MODEL = "google/embeddinggemma-300m"
BASELINE_EMBEDDING_MODEL = "intfloat/multilingual-e5-base"
REFUSAL_MESSAGE = "Não encontrei informação suficiente no acervo para responder com segurança."

USFM_BOOK_IDS: tuple[str, ...] = (
    "GEN", "EXO", "LEV", "NUM", "DEU", "JOS", "JDG", "RUT", "1SA", "2SA",
    "1KI", "2KI", "1CH", "2CH", "EZR", "NEH", "TOB", "JDT", "EST", "1MA",
    "2MA", "JOB", "PSA", "PRO", "ECC", "SNG", "WIS", "SIR", "ISA", "JER",
    "LAM", "BAR", "EZK", "DAN", "HOS", "JOL", "AMO", "OBA", "JON", "MIC",
    "NAM", "HAB", "ZEP", "HAG", "ZEC", "MAL", "MAT", "MRK", "LUK", "JHN",
    "ACT", "ROM", "1CO", "2CO", "GAL", "EPH", "PHP", "COL", "1TH", "2TH",
    "1TI", "2TI", "TIT", "PHM", "HEB", "JAS", "1PE", "2PE", "1JN", "2JN",
    "3JN", "JUD", "REV",
)
_USFM_SET = frozenset(USFM_BOOK_IDS)
_SEGMENT_ID_RE = re.compile(r"^s([1-9]\d*)$")
_SHA256_RE = re.compile(r"^[0-9a-f]{64}$")
_REFUSAL_REASONS = frozenset({
    "no_hits",
    "model_insufficient_evidence",
    "invalid_citations_after_retry",
    "synthesis_validation_failed",
})

BibleMentionType = Literal["explicit", "thematic"]
SearchMode = Literal["hybrid_rrf", "lexical_bm25", "vector"]
ChunkingMode = Literal["llm_contextual", "deterministic_baseline"]
RefusalReason = Literal[
    "no_hits",
    "model_insufficient_evidence",
    "invalid_citations_after_retry",
    "synthesis_validation_failed",
]
SchemaName = Literal["chunking", "synthesis"]


def _require_non_empty_str(value: Any, field_name: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"Campo '{field_name}' deve ser texto não vazio.")
    return value


def _require_positive_int(value: Any, field_name: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value < 1:
        raise ValueError(f"Campo '{field_name}' deve ser inteiro >= 1.")
    return value


def _require_non_negative_int(value: Any, field_name: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        raise ValueError(f"Campo '{field_name}' deve ser inteiro >= 0.")
    return value


def _require_finite_number(value: Any, field_name: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise ValueError(f"Campo '{field_name}' deve ser número finito.")
    return float(value)


def _require_time_span(start_sec: Any, end_sec: Any) -> tuple[float, float]:
    start = _require_finite_number(start_sec, "start_sec")
    end = _require_finite_number(end_sec, "end_sec")
    if start < 0 or end <= start:
        raise ValueError("Intervalo temporal inválido: exige 0 <= start_sec < end_sec.")
    return start, end


def parse_segment_number(segment_id: str) -> int:
    if not isinstance(segment_id, str):
        raise ValueError("segment_id deve ser string.")
    match = _SEGMENT_ID_RE.match(segment_id)
    if not match:
        raise ValueError(f"segment_id inválido: '{segment_id}'. Esperado padrão s1..sN.")
    return int(match.group(1))


def _validate_contiguous_segment_ids(segment_ids: Any) -> tuple[str, ...]:
    if not isinstance(segment_ids, (list, tuple)) or not segment_ids:
        raise ValueError("segment_ids deve ser sequência não vazia.")
    normalized: list[str] = []
    expected: int | None = None
    for raw_id in segment_ids:
        if not isinstance(raw_id, str):
            raise ValueError("Cada item de segment_ids deve ser string.")
        num = parse_segment_number(raw_id)
        if expected is not None and num != expected:
            raise ValueError("segment_ids deve ser estritamente contíguo e ordenado sem lacunas.")
        expected = num + 1
        normalized.append(raw_id)
    return tuple(normalized)


@dataclass(frozen=True)
class TranscriptSegment:
    segment_id: str
    video_id: str
    index: int
    start_sec: float
    end_sec: float
    text_original: str
    text_clean: str
    language: str | None
    source_cue_indices: tuple[int, ...]

    def __post_init__(self) -> None:
        _require_non_empty_str(self.segment_id, "segment_id")
        _require_non_empty_str(self.video_id, "video_id")
        idx = _require_positive_int(self.index, "index")
        if parse_segment_number(self.segment_id) != idx:
            raise ValueError("segment_id não corresponde ao index numérico.")
        start, end = _require_time_span(self.start_sec, self.end_sec)
        object.__setattr__(self, "start_sec", start)
        object.__setattr__(self, "end_sec", end)
        _require_non_empty_str(self.text_original, "text_original")
        _require_non_empty_str(self.text_clean, "text_clean")
        if self.language is not None:
            _require_non_empty_str(self.language, "language")
        if not isinstance(self.source_cue_indices, (list, tuple)) or not self.source_cue_indices:
            raise ValueError("source_cue_indices deve conter ao menos um índice de cue.")
        cues: list[int] = []
        prev = 0
        for cue in self.source_cue_indices:
            cue_int = _require_positive_int(cue, "source_cue_indices[]")
            if cue_int <= prev:
                raise ValueError("source_cue_indices deve estar em ordem estritamente crescente.")
            prev = cue_int
            cues.append(cue_int)
        object.__setattr__(self, "source_cue_indices", tuple(cues))

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> TranscriptSegment:
        return cls(
            segment_id=data["segment_id"],
            video_id=data["video_id"],
            index=data["index"],
            start_sec=data["start_sec"],
            end_sec=data["end_sec"],
            text_original=data["text_original"],
            text_clean=data["text_clean"],
            language=data.get("language"),
            source_cue_indices=tuple(data["source_cue_indices"]),
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "segment_id": self.segment_id,
            "video_id": self.video_id,
            "index": self.index,
            "start_sec": self.start_sec,
            "end_sec": self.end_sec,
            "text_original": self.text_original,
            "text_clean": self.text_clean,
            "language": self.language,
            "source_cue_indices": list(self.source_cue_indices),
        }


@dataclass(frozen=True)
class TranscriptDocument:
    video_id: str
    video_title: str
    preacher_name: str
    language: str
    source_hash: str
    manifest_path: str
    vtt_path: str
    segments: tuple[TranscriptSegment, ...]

    def __post_init__(self) -> None:
        _require_non_empty_str(self.video_id, "video_id")
        _require_non_empty_str(self.video_title, "video_title")
        _require_non_empty_str(self.preacher_name, "preacher_name")
        _require_non_empty_str(self.language, "language")
        _require_non_empty_str(self.manifest_path, "manifest_path")
        _require_non_empty_str(self.vtt_path, "vtt_path")
        if not isinstance(self.source_hash, str) or not _SHA256_RE.match(self.source_hash):
            raise ValueError("source_hash deve ser SHA-256 hexadecimal minúsculo de 64 caracteres.")
        if not isinstance(self.segments, (list, tuple)) or not self.segments:
            raise ValueError("TranscriptDocument deve conter ao menos um segmento.")
        segs = tuple(self.segments)
        prev_start = -1.0
        for expected_idx, seg in enumerate(segs, 1):
            if not isinstance(seg, TranscriptSegment):
                raise ValueError("Item inválido em segments.")
            if seg.video_id != self.video_id or seg.index != expected_idx:
                raise ValueError("Segmentos devem pertencer ao mesmo video_id e seguir 1..N.")
            if seg.start_sec < prev_start:
                raise ValueError("Segmentos devem estar ordenados por start_sec.")
            prev_start = seg.start_sec
        object.__setattr__(self, "segments", segs)


@dataclass(frozen=True)
class BibleReference:
    book_id: str
    chapter: int
    verse_start: int | None
    verse_end: int | None
    label: str
    mention_type: BibleMentionType

    def __post_init__(self) -> None:
        if not isinstance(self.book_id, str) or self.book_id not in _USFM_SET:
            raise ValueError(f"book_id USFM inválido ou fora da BLIVRE: '{self.book_id}'.")
        _require_positive_int(self.chapter, "chapter")
        _require_non_empty_str(self.label, "label")
        if self.mention_type not in ("explicit", "thematic"):
            raise ValueError("mention_type deve ser 'explicit' ou 'thematic'.")
        if self.verse_start is None and self.verse_end is None:
            return
        v_start = _require_positive_int(self.verse_start, "verse_start")
        v_end = _require_positive_int(self.verse_end, "verse_end")
        if v_end < v_start:
            raise ValueError("verse_end deve ser >= verse_start.")

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> BibleReference:
        return cls(
            book_id=data["book_id"],
            chapter=data["chapter"],
            verse_start=data["verse_start"],
            verse_end=data["verse_end"],
            label=data["label"],
            mention_type=data["mention_type"],
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "book_id": self.book_id,
            "chapter": self.chapter,
            "verse_start": self.verse_start,
            "verse_end": self.verse_end,
            "label": self.label,
            "mention_type": self.mention_type,
        }


@dataclass(frozen=True)
class LlmChunkBoundary:
    segment_start_id: str
    segment_end_id: str
    topic: str
    context_description: str
    bible_references: tuple[BibleReference, ...]
    boundary_reason: str | None = None

    def __post_init__(self) -> None:
        start_num = parse_segment_number(self.segment_start_id)
        end_num = parse_segment_number(self.segment_end_id)
        if end_num < start_num:
            raise ValueError("segment_end_id não pode ser anterior a segment_start_id.")
        _require_non_empty_str(self.topic, "topic")
        _require_non_empty_str(self.context_description, "context_description")
        if self.boundary_reason is not None:
            _require_non_empty_str(self.boundary_reason, "boundary_reason")
        if not isinstance(self.bible_references, (list, tuple)):
            raise ValueError("bible_references deve ser sequência.")
        refs = tuple(
            ref if isinstance(ref, BibleReference) else BibleReference.from_dict(ref)
            for ref in self.bible_references
        )
        object.__setattr__(self, "bible_references", refs)


@dataclass(frozen=True)
class ChunkDraft:
    video_id: str
    video_title: str
    preacher_name: str
    chunk_id: str
    segment_ids: tuple[str, ...]
    start_sec: float
    end_sec: float
    language: str
    topic: str
    bible_references: tuple[BibleReference, ...]
    text_original: str
    text_clean: str
    context_description: str
    text_search: str
    text_embedding: str
    source_hash: str
    index_version: str
    created_at: str

    def __post_init__(self) -> None:
        for field_name in (
            "video_id",
            "video_title",
            "preacher_name",
            "chunk_id",
            "language",
            "topic",
            "text_original",
            "text_clean",
            "text_search",
            "text_embedding",
            "index_version",
            "created_at",
        ):
            _require_non_empty_str(getattr(self, field_name), field_name)
        if not isinstance(self.context_description, str):
            raise ValueError("context_description deve ser string.")
        if not isinstance(self.source_hash, str) or not _SHA256_RE.match(self.source_hash):
            raise ValueError("source_hash deve ser SHA-256 hexadecimal minúsculo de 64 caracteres.")
        object.__setattr__(self, "segment_ids", _validate_contiguous_segment_ids(self.segment_ids))
        start, end = _require_time_span(self.start_sec, self.end_sec)
        object.__setattr__(self, "start_sec", start)
        object.__setattr__(self, "end_sec", end)
        if not isinstance(self.bible_references, (list, tuple)):
            raise ValueError("bible_references deve ser sequência.")
        refs = tuple(
            ref if isinstance(ref, BibleReference) else BibleReference.from_dict(ref)
            for ref in self.bible_references
        )
        object.__setattr__(self, "bible_references", refs)


@dataclass(frozen=True)
class Chunk(ChunkDraft):
    embedding: tuple[float, ...]
    embedding_model: str
    embedding_dim: int = EMBEDDING_DIMENSION

    def __post_init__(self) -> None:
        super().__post_init__()
        _require_non_empty_str(self.embedding_model, "embedding_model")
        if isinstance(self.embedding_dim, bool) or self.embedding_dim != EMBEDDING_DIMENSION:
            raise ValueError(f"embedding_dim deve ser exatamente {EMBEDDING_DIMENSION}.")
        if not isinstance(self.embedding, (list, tuple)) or len(self.embedding) != EMBEDDING_DIMENSION:
            raise ValueError(f"embedding deve conter exatamente {EMBEDDING_DIMENSION} coordenadas.")
        coords = tuple(_require_finite_number(v, "embedding[]") for v in self.embedding)
        object.__setattr__(self, "embedding", coords)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> Chunk:
        return cls(
            video_id=data["video_id"],
            video_title=data["video_title"],
            preacher_name=data["preacher_name"],
            chunk_id=data["chunk_id"],
            segment_ids=tuple(data["segment_ids"]),
            start_sec=data["start_sec"],
            end_sec=data["end_sec"],
            language=data["language"],
            topic=data["topic"],
            bible_references=tuple(BibleReference.from_dict(r) for r in data["bible_references"]),
            text_original=data["text_original"],
            text_clean=data["text_clean"],
            context_description=data["context_description"],
            text_search=data["text_search"],
            text_embedding=data["text_embedding"],
            source_hash=data["source_hash"],
            index_version=data["index_version"],
            created_at=data["created_at"],
            embedding=tuple(data["embedding"]),
            embedding_model=data["embedding_model"],
            embedding_dim=data["embedding_dim"],
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "video_id": self.video_id,
            "video_title": self.video_title,
            "preacher_name": self.preacher_name,
            "chunk_id": self.chunk_id,
            "segment_ids": list(self.segment_ids),
            "start_sec": self.start_sec,
            "end_sec": self.end_sec,
            "language": self.language,
            "topic": self.topic,
            "bible_references": [ref.to_dict() for ref in self.bible_references],
            "text_original": self.text_original,
            "text_clean": self.text_clean,
            "context_description": self.context_description,
            "text_search": self.text_search,
            "text_embedding": self.text_embedding,
            "source_hash": self.source_hash,
            "index_version": self.index_version,
            "created_at": self.created_at,
            "embedding": list(self.embedding),
            "embedding_model": self.embedding_model,
            "embedding_dim": self.embedding_dim,
        }


@dataclass(frozen=True)
class SearchHit:
    chunk_id: str
    video_id: str
    video_title: str
    preacher_name: str
    segment_ids: tuple[str, ...]
    start_sec: float
    end_sec: float
    language: str
    topic: str
    bible_references: tuple[BibleReference, ...]
    text_original: str
    score: float
    lexical_rank: int | None
    vector_rank: int | None
    lexical_score: float | None
    vector_score: float | None

    def __post_init__(self) -> None:
        for field_name in (
            "chunk_id",
            "video_id",
            "video_title",
            "preacher_name",
            "language",
            "topic",
            "text_original",
        ):
            _require_non_empty_str(getattr(self, field_name), field_name)
        object.__setattr__(self, "segment_ids", _validate_contiguous_segment_ids(self.segment_ids))
        start, end = _require_time_span(self.start_sec, self.end_sec)
        object.__setattr__(self, "start_sec", start)
        object.__setattr__(self, "end_sec", end)
        score = _require_finite_number(self.score, "score")
        if score < 0:
            raise ValueError("score deve ser >= 0.")
        object.__setattr__(self, "score", score)
        if self.lexical_rank is not None:
            _require_positive_int(self.lexical_rank, "lexical_rank")
        if self.vector_rank is not None:
            _require_positive_int(self.vector_rank, "vector_rank")
        if self.lexical_rank is None and self.vector_rank is None:
            raise ValueError("SearchHit exige ao menos lexical_rank ou vector_rank.")
        if self.lexical_score is not None:
            object.__setattr__(
                self, "lexical_score", _require_finite_number(self.lexical_score, "lexical_score")
            )
        if self.vector_score is not None:
            object.__setattr__(
                self, "vector_score", _require_finite_number(self.vector_score, "vector_score")
            )
        if not isinstance(self.bible_references, (list, tuple)):
            raise ValueError("bible_references deve ser sequência.")
        refs = tuple(
            ref if isinstance(ref, BibleReference) else BibleReference.from_dict(ref)
            for ref in self.bible_references
        )
        object.__setattr__(self, "bible_references", refs)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> SearchHit:
        return cls(
            chunk_id=data["chunk_id"],
            video_id=data["video_id"],
            video_title=data["video_title"],
            preacher_name=data["preacher_name"],
            segment_ids=tuple(data["segment_ids"]),
            start_sec=data["start_sec"],
            end_sec=data["end_sec"],
            language=data["language"],
            topic=data["topic"],
            bible_references=tuple(BibleReference.from_dict(r) for r in data["bible_references"]),
            text_original=data["text_original"],
            score=data["score"],
            lexical_rank=data["lexical_rank"],
            vector_rank=data["vector_rank"],
            lexical_score=data["lexical_score"],
            vector_score=data["vector_score"],
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "chunk_id": self.chunk_id,
            "video_id": self.video_id,
            "video_title": self.video_title,
            "preacher_name": self.preacher_name,
            "segment_ids": list(self.segment_ids),
            "start_sec": self.start_sec,
            "end_sec": self.end_sec,
            "language": self.language,
            "topic": self.topic,
            "bible_references": [ref.to_dict() for ref in self.bible_references],
            "text_original": self.text_original,
            "score": self.score,
            "lexical_rank": self.lexical_rank,
            "vector_rank": self.vector_rank,
            "lexical_score": self.lexical_score,
            "vector_score": self.vector_score,
        }


@dataclass(frozen=True)
class RawLlmCitation:
    chunk_id: str
    video_id: str

    def __post_init__(self) -> None:
        _require_non_empty_str(self.chunk_id, "chunk_id")
        _require_non_empty_str(self.video_id, "video_id")

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> RawLlmCitation:
        if not isinstance(data, dict):
            raise ValueError("Item de citations em RawSynthesisOutput deve ser objeto.")
        extra_keys = set(data.keys()) - {"chunk_id", "video_id"}
        if extra_keys:
            raise ValueError(
                f"Campos não permitidos em RawLlmCitation: {sorted(extra_keys)}. "
                "A IA deve informar apenas 'chunk_id' e 'video_id'."
            )
        return cls(
            chunk_id=data["chunk_id"],
            video_id=data["video_id"],
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "chunk_id": self.chunk_id,
            "video_id": self.video_id,
        }


@dataclass(frozen=True)
class RawSynthesisOutput:
    status: Literal["answered", "insufficient_evidence"]
    answer: str
    citations: tuple[RawLlmCitation, ...]

    def __post_init__(self) -> None:
        if self.status not in ("answered", "insufficient_evidence"):
            raise ValueError("status inválido em RawSynthesisOutput.")
        _require_non_empty_str(self.answer, "answer")
        if not isinstance(self.citations, (list, tuple)):
            raise ValueError("citations deve ser sequência.")
        items = tuple(
            c if isinstance(c, RawLlmCitation) else RawLlmCitation.from_dict(c)
            for c in self.citations
        )
        object.__setattr__(self, "citations", items)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> RawSynthesisOutput:
        if not isinstance(data, dict):
            raise ValueError("RawSynthesisOutput exige dicionário JSON.")
        return cls(
            status=data["status"],
            answer=data["answer"],
            citations=tuple(RawLlmCitation.from_dict(c) for c in data["citations"]),
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "status": self.status,
            "answer": self.answer,
            "citations": [c.to_dict() for c in self.citations],
        }


@dataclass(frozen=True)
class Citation:
    chunk_id: str
    video_id: str
    video_title: str
    preacher_name: str
    start_sec: float
    end_sec: float
    text_original: str

    def __post_init__(self) -> None:
        for field_name in (
            "chunk_id",
            "video_id",
            "video_title",
            "preacher_name",
            "text_original",
        ):
            _require_non_empty_str(getattr(self, field_name), field_name)
        start, end = _require_time_span(self.start_sec, self.end_sec)
        object.__setattr__(self, "start_sec", start)
        object.__setattr__(self, "end_sec", end)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> Citation:
        return cls(
            chunk_id=data["chunk_id"],
            video_id=data["video_id"],
            video_title=data["video_title"],
            preacher_name=data["preacher_name"],
            start_sec=data["start_sec"],
            end_sec=data["end_sec"],
            text_original=data["text_original"],
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "chunk_id": self.chunk_id,
            "video_id": self.video_id,
            "video_title": self.video_title,
            "preacher_name": self.preacher_name,
            "start_sec": self.start_sec,
            "end_sec": self.end_sec,
            "text_original": self.text_original,
        }


@dataclass(frozen=True)
class TokenUsage:
    input_tokens: int
    output_tokens: int
    thinking_tokens: int
    cache_read_tokens: int
    total_tokens: int

    def __post_init__(self) -> None:
        for field_name in (
            "input_tokens",
            "output_tokens",
            "thinking_tokens",
            "cache_read_tokens",
            "total_tokens",
        ):
            _require_non_negative_int(getattr(self, field_name), field_name)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> TokenUsage:
        return cls(
            input_tokens=int(data.get("input_tokens", 0)),
            output_tokens=int(data.get("output_tokens", 0)),
            thinking_tokens=int(data.get("thinking_tokens", 0)),
            cache_read_tokens=int(data.get("cache_read_tokens", 0)),
            total_tokens=int(data.get("total_tokens", 0)),
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "input_tokens": self.input_tokens,
            "output_tokens": self.output_tokens,
            "thinking_tokens": self.thinking_tokens,
            "cache_read_tokens": self.cache_read_tokens,
            "total_tokens": self.total_tokens,
        }


@dataclass(frozen=True)
class SearchLatency:
    embedding_ms: float
    search_ms: float
    synthesis_ms: float
    total_ms: float

    def __post_init__(self) -> None:
        for field_name in ("embedding_ms", "search_ms", "synthesis_ms", "total_ms"):
            val = _require_finite_number(getattr(self, field_name), field_name)
            if val < 0:
                raise ValueError(f"{field_name} deve ser >= 0.")
            object.__setattr__(self, field_name, val)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> SearchLatency:
        return cls(
            embedding_ms=data["embedding_ms"],
            search_ms=data["search_ms"],
            synthesis_ms=data["synthesis_ms"],
            total_ms=data["total_ms"],
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "embedding_ms": self.embedding_ms,
            "search_ms": self.search_ms,
            "synthesis_ms": self.synthesis_ms,
            "total_ms": self.total_ms,
        }


@dataclass(frozen=True)
class Answer:
    status: Literal["answered", "insufficient_evidence"]
    answer: str
    citations: tuple[Citation, ...]
    refusal_reason: RefusalReason | None
    usage: TokenUsage | None = None
    latency_ms: SearchLatency | None = None

    def __post_init__(self) -> None:
        if not isinstance(self.citations, (list, tuple)):
            raise ValueError("citations deve ser sequência.")
        items = tuple(
            c if isinstance(c, Citation) else Citation.from_dict(c) for c in self.citations
        )
        object.__setattr__(self, "citations", items)
        if self.usage is not None and not isinstance(self.usage, TokenUsage):
            raise ValueError("usage deve ser instância de TokenUsage ou None.")
        if self.latency_ms is not None and not isinstance(self.latency_ms, SearchLatency):
            raise ValueError("latency_ms deve ser instância de SearchLatency ou None.")
        if self.status == "answered":
            _require_non_empty_str(self.answer, "answer")
            if not items:
                raise ValueError("Resposta 'answered' exige ao menos uma citação verificada.")
            if self.refusal_reason is not None:
                raise ValueError("Resposta 'answered' exige refusal_reason=None.")
        elif self.status == "insufficient_evidence":
            if self.answer != REFUSAL_MESSAGE:
                raise ValueError("Recusa exige a mensagem canônica REFUSAL_MESSAGE.")
            if items:
                raise ValueError("Recusa 'insufficient_evidence' não pode conter citações.")
            if self.refusal_reason not in _REFUSAL_REASONS:
                raise ValueError(f"refusal_reason inválido: '{self.refusal_reason}'.")
        else:
            raise ValueError(f"status inválido em Answer: '{self.status}'.")

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> Answer:
        usage = TokenUsage.from_dict(data["usage"]) if data.get("usage") is not None else None
        latency = (
            SearchLatency.from_dict(data["latency_ms"])
            if data.get("latency_ms") is not None
            else None
        )
        return cls(
            status=data["status"],
            answer=data["answer"],
            citations=tuple(Citation.from_dict(c) for c in data["citations"]),
            refusal_reason=data.get("refusal_reason"),
            usage=usage,
            latency_ms=latency,
        )

    def to_dict(self) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "status": self.status,
            "answer": self.answer,
            "citations": [c.to_dict() for c in self.citations],
            "refusal_reason": self.refusal_reason,
        }
        if self.usage is not None:
            payload["usage"] = self.usage.to_dict()
        if self.latency_ms is not None:
            payload["latency_ms"] = self.latency_ms.to_dict()
        return payload


def _schema_path(name: SchemaName) -> Path:
    filename = "chunking_schema.json" if name == "chunking" else "synthesis_schema.json"
    return Path(__file__).resolve().parent / "schemas" / filename


def load_schema(name: SchemaName) -> dict[str, Any]:
    path = _schema_path(name)
    with path.open("r", encoding="utf-8") as stream:
        return json.load(stream)


def validate_against_schema(payload: Any, name: SchemaName) -> None:
    import jsonschema

    schema = load_schema(name)
    validator = jsonschema.Draft202012Validator(schema)
    errors = sorted(validator.iter_errors(payload), key=lambda err: list(err.absolute_path))
    if errors:
        first = errors[0]
        location = ".".join(str(p) for p in first.absolute_path) or "<root>"
        raise ValueError(f"Falha no schema '{name}' em {location}: {first.message}")
