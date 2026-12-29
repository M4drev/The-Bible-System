"""Montador determinístico de chunks por IDs, overlap (30–60 tokens), trava de teto e modo baseline."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
import math
import re
from typing import Any, Callable, Sequence

from .contracts import (
    BibleReference,
    ChunkDraft,
    LlmChunkBoundary,
    TranscriptDocument,
    TranscriptSegment,
    parse_segment_number,
)
from .ports import ChunkingOptions

TokenCounter = Callable[[str], int]
BoundaryProvider = Callable[[TranscriptDocument, ChunkingOptions], Sequence[LlmChunkBoundary]]

_SUBWORD_SCAN_RE = re.compile(r"\w+|[^\w\s]", re.UNICODE)
_NATURAL_BREAK_GAP_SEC = 1.0


def estimate_subword_tokens(text: str) -> int:
    """Estimador determinístico offline calibrado para tokenizadores subword multilíngues (SentencePiece/Unigram)."""
    if not text:
        return 0
    total = 0
    for token in _SUBWORD_SCAN_RE.findall(text):
        if token.isalnum():
            total += max(1, math.ceil(len(token) / 6))
        else:
            total += 1
    return total


def make_hf_token_counter(tokenizer: Any) -> TokenCounter:
    """Adapta um tokenizador HuggingFace/SentenceTransformers real sem truncamento silencioso."""

    def _count(text: str) -> int:
        if not text:
            return 0
        encoded = tokenizer.encode(text, add_special_tokens=False)
        return len(encoded)

    return _count


def format_text_search(
    *,
    preacher_name: str,
    topic: str,
    bible_references: Sequence[BibleReference],
    context_description: str,
    text_clean: str,
) -> str:
    """Monta a visão enriquecida de busca léxica (BM25) sem alterar text_original."""
    header_parts = [preacher_name.strip(), topic.strip()]
    refs_label = ", ".join(ref.label.strip() for ref in bible_references if ref.label.strip())
    if refs_label:
        header_parts.append(refs_label)
    ctx = context_description.strip()
    clean = text_clean.strip()
    body = f"{ctx} {clean}".strip() if ctx else clean
    return " | ".join([*header_parts, body])


def format_text_embedding(
    *,
    video_title: str,
    topic: str,
    context_description: str,
    text_clean: str,
) -> str:
    """Monta o texto para embedding no formato oficial 'title: ... | text: ...' do EmbeddingGemma."""
    clean_title = video_title.strip()
    clean_topic = topic.strip()
    if clean_topic and clean_topic != clean_title:
        title_header = f"{clean_title} - {clean_topic}"
    else:
        title_header = clean_title
    ctx = context_description.strip()
    clean = text_clean.strip()
    body = f"{ctx} {clean}".strip() if ctx else clean
    return f"title: {title_header} | text: {body}"


@dataclass(frozen=True)
class _CoreBlockSpec:
    start_idx: int
    end_idx: int
    topic: str
    context_description: str
    bible_references: tuple[BibleReference, ...]


def _validate_chunking_options(options: ChunkingOptions) -> None:
    if not isinstance(options.index_version, str) or not options.index_version.strip():
        raise ValueError("index_version deve ser texto não vazio.")
    if options.target_min_tokens < 1:
        raise ValueError("target_min_tokens deve ser >= 1.")
    if options.target_max_tokens < options.target_min_tokens:
        raise ValueError("target_max_tokens deve ser >= target_min_tokens.")
    if options.hard_token_ceiling < options.target_max_tokens:
        raise ValueError("hard_token_ceiling deve ser >= target_max_tokens.")
    if options.overlap_min_tokens < 0 or options.overlap_max_tokens < options.overlap_min_tokens:
        raise ValueError("Faixa de overlap inválida: exige 0 <= overlap_min_tokens <= overlap_max_tokens.")
    if options.overlap_max_tokens >= options.hard_token_ceiling:
        raise ValueError("overlap_max_tokens deve ser estritamente menor que hard_token_ceiling.")


def _validate_and_convert_llm_boundaries(
    document: TranscriptDocument,
    boundaries: Sequence[LlmChunkBoundary],
) -> list[_CoreBlockSpec]:
    if not boundaries:
        raise ValueError("A lista de fronteiras de chunking não pode ser vazia.")

    total_segments = len(document.segments)
    specs: list[_CoreBlockSpec] = []
    expected_start = 1

    for pos, boundary in enumerate(boundaries, 1):
        if not isinstance(boundary, LlmChunkBoundary):
            raise ValueError(f"Item {pos} inválido: esperado LlmChunkBoundary.")
        start_idx = parse_segment_number(boundary.segment_start_id)
        end_idx = parse_segment_number(boundary.segment_end_id)

        if start_idx != expected_start:
            if start_idx > expected_start:
                raise ValueError(
                    f"Lacuna detectada nas fronteiras de chunking: esperado 's{expected_start}', recebido 's{start_idx}'."
                )
            raise ValueError(
                f"Sobreposição ou regressão nas fronteiras de chunking: esperado 's{expected_start}', recebido 's{start_idx}'."
            )
        if end_idx > total_segments:
            raise ValueError(
                f"Fronteira 's{end_idx}' excede o último segmento do documento ('s{total_segments}')."
            )

        specs.append(
            _CoreBlockSpec(
                start_idx=start_idx,
                end_idx=end_idx,
                topic=boundary.topic,
                context_description=boundary.context_description,
                bible_references=boundary.bible_references,
            )
        )
        expected_start = end_idx + 1

    if expected_start - 1 != total_segments:
        raise ValueError(
            f"Cobertura incompleta das fronteiras: terminou em 's{expected_start - 1}', mas o documento vai até 's{total_segments}'."
        )
    return specs


def _enforce_hard_token_ceiling(
    document: TranscriptDocument,
    core_blocks: Sequence[_CoreBlockSpec],
    hard_token_ceiling: int,
    overlap_max_tokens: int,
    token_counter: TokenCounter,
) -> list[_CoreBlockSpec]:
    """Divide em fronteiras de segmento (fim de frase) qualquer bloco que exceda o teto físico seguro."""
    segments = document.segments
    safe_blocks: list[_CoreBlockSpec] = []

    def embedding_tokens(seg_slice: Sequence[TranscriptSegment], block: _CoreBlockSpec) -> int:
        joined_clean = " ".join(s.text_clean for s in seg_slice)
        emb_text = format_text_embedding(
            video_title=document.video_title,
            topic=block.topic,
            context_description=block.context_description,
            text_clean=joined_clean,
        )
        return token_counter(emb_text)

    for block in core_blocks:
        full_slice = segments[block.start_idx - 1 : block.end_idx]
        block_budget = (
            hard_token_ceiling
            if block.start_idx == 1
            else max(1, hard_token_ceiling - overlap_max_tokens)
        )
        if embedding_tokens(full_slice, block) <= block_budget or (
            len(full_slice) == 1 and embedding_tokens(full_slice, block) <= hard_token_ceiling
        ):
            safe_blocks.append(block)
            continue

        sub_start = block.start_idx
        cursor = block.start_idx
        while cursor <= block.end_idx:
            candidate_slice = segments[sub_start - 1 : cursor]
            cand_tokens = embedding_tokens(candidate_slice, block)
            sub_budget = (
                hard_token_ceiling
                if sub_start == 1
                else max(1, hard_token_ceiling - overlap_max_tokens)
            )
            if cand_tokens <= sub_budget:
                cursor += 1
                continue

            if cursor == sub_start:
                if cand_tokens <= hard_token_ceiling:
                    cursor += 1
                    continue
                raise ValueError(
                    f"O segmento 's{cursor}' isolado ({cand_tokens} tokens com prefixo) excede hard_token_ceiling={hard_token_ceiling}; truncamento silencioso proibido."
                )

            safe_blocks.append(
                _CoreBlockSpec(
                    start_idx=sub_start,
                    end_idx=cursor - 1,
                    topic=block.topic,
                    context_description=block.context_description,
                    bible_references=block.bible_references,
                )
            )
            sub_start = cursor

        if sub_start <= block.end_idx:
            safe_blocks.append(
                _CoreBlockSpec(
                    start_idx=sub_start,
                    end_idx=block.end_idx,
                    topic=block.topic,
                    context_description=block.context_description,
                    bible_references=block.bible_references,
                )
            )

    return safe_blocks


def _compute_overlap_start_idx(
    document: TranscriptDocument,
    current_block: _CoreBlockSpec,
    previous_block: _CoreBlockSpec,
    options: ChunkingOptions,
    token_counter: TokenCounter,
) -> int:
    """Recua segmentos inteiros à esquerda visando 30–60 tokens sem estourar o teto nem engolir o core anterior."""
    if options.overlap_max_tokens == 0 or current_block.start_idx <= 1:
        return current_block.start_idx

    segments = document.segments
    if previous_block.end_idx > previous_block.start_idx:
        min_allowed_idx = previous_block.start_idx + 1
    else:
        min_allowed_idx = previous_block.start_idx

    chosen_start = current_block.start_idx
    for candidate_idx in range(current_block.start_idx - 1, min_allowed_idx - 1, -1):
        overlap_clean = " ".join(
            s.text_clean for s in segments[candidate_idx - 1 : current_block.start_idx - 1]
        )
        overlap_tokens = token_counter(overlap_clean)
        if overlap_tokens > options.overlap_max_tokens:
            break

        full_clean = " ".join(
            s.text_clean for s in segments[candidate_idx - 1 : current_block.end_idx]
        )
        full_emb = format_text_embedding(
            video_title=document.video_title,
            topic=current_block.topic,
            context_description=current_block.context_description,
            text_clean=full_clean,
        )
        if token_counter(full_emb) > options.hard_token_ceiling:
            break

        chosen_start = candidate_idx
        if overlap_tokens >= options.overlap_min_tokens:
            break

    return chosen_start


def reconstruct_segments_without_overlap(
    document: TranscriptDocument,
    chunks: Sequence[ChunkDraft],
) -> tuple[TranscriptSegment, ...]:
    """Reconstrói a sequência canônica de segmentos removendo apenas a repetição de overlap entre chunks."""
    if not chunks:
        raise ValueError("Não é possível reconstruir transcrição a partir de lista vazia de chunks.")

    seg_by_id = {seg.segment_id: seg for seg in document.segments}
    reconstructed: list[TranscriptSegment] = []
    highest_covered_idx = 0

    for pos, chunk in enumerate(chunks, 1):
        expected_chunk_id = f"{document.video_id}_{pos:04d}"
        if chunk.chunk_id != expected_chunk_id:
            raise ValueError(
                f"chunk_id fora do padrão determinístico: esperado '{expected_chunk_id}', obtido '{chunk.chunk_id}'."
            )
        if chunk.video_id != document.video_id:
            raise ValueError("Chunk pertence a um video_id diferente do TranscriptDocument.")

        for sid in chunk.segment_ids:
            if sid not in seg_by_id:
                raise ValueError(f"Chunk '{chunk.chunk_id}' referencia segmento inexistente '{sid}'.")

        first_idx = parse_segment_number(chunk.segment_ids[0])
        last_idx = parse_segment_number(chunk.segment_ids[-1])

        if pos == 1 and first_idx != 1:
            raise ValueError(f"Primeiro chunk deve iniciar em 's1', mas iniciou em 's{first_idx}'.")
        if first_idx > highest_covered_idx + 1:
            raise ValueError(
                f"Lacuna detectada entre chunks: cobertura parou em 's{highest_covered_idx}' e retomou em 's{first_idx}'."
            )
        if last_idx <= highest_covered_idx:
            raise ValueError(
                f"Chunk redundante '{chunk.chunk_id}' não avança além de 's{highest_covered_idx}'."
            )

        included_segments = [seg_by_id[sid] for sid in chunk.segment_ids]
        expected_start_sec = included_segments[0].start_sec
        expected_end_sec = included_segments[-1].end_sec
        if chunk.start_sec != expected_start_sec or chunk.end_sec != expected_end_sec:
            raise ValueError(
                f"Timestamps de '{chunk.chunk_id}' ({chunk.start_sec}..{chunk.end_sec}) divergem dos segmentos reais ({expected_start_sec}..{expected_end_sec})."
            )

        expected_original = " ".join(seg.text_original for seg in included_segments)
        if chunk.text_original != expected_original:
            raise ValueError(
                f"Violação de imutabilidade em '{chunk.chunk_id}': text_original diverge dos segmentos originais."
            )

        for seg in included_segments:
            if seg.index > highest_covered_idx:
                reconstructed.append(seg)

        highest_covered_idx = last_idx

    if tuple(reconstructed) != document.segments:
        raise ValueError(
            "Falha na prova de perda zero: segmentos reconstruídos sem overlap não coincidem integralmente com o documento original."
        )

    return tuple(reconstructed)


def _assemble_from_core_specs(
    document: TranscriptDocument,
    core_specs: Sequence[_CoreBlockSpec],
    options: ChunkingOptions,
    *,
    token_counter: TokenCounter,
    created_at: str | None = None,
) -> tuple[ChunkDraft, ...]:
    _validate_chunking_options(options)
    safe_blocks = _enforce_hard_token_ceiling(
        document,
        core_specs,
        options.hard_token_ceiling,
        options.overlap_max_tokens,
        token_counter,
    )

    timestamp = created_at or datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    segments = document.segments
    drafts: list[ChunkDraft] = []

    for idx, block in enumerate(safe_blocks):
        if idx == 0:
            effective_start = block.start_idx
        else:
            effective_start = _compute_overlap_start_idx(
                document,
                block,
                safe_blocks[idx - 1],
                options,
                token_counter,
            )

        included = segments[effective_start - 1 : block.end_idx]
        text_original = " ".join(seg.text_original for seg in included)
        text_clean = " ".join(seg.text_clean for seg in included)
        text_search = format_text_search(
            preacher_name=document.preacher_name,
            topic=block.topic,
            bible_references=block.bible_references,
            context_description=block.context_description,
            text_clean=text_clean,
        )
        text_embedding = format_text_embedding(
            video_title=document.video_title,
            topic=block.topic,
            context_description=block.context_description,
            text_clean=text_clean,
        )

        drafts.append(
            ChunkDraft(
                video_id=document.video_id,
                video_title=document.video_title,
                preacher_name=document.preacher_name,
                chunk_id=f"{document.video_id}_{idx + 1:04d}",
                segment_ids=tuple(seg.segment_id for seg in included),
                start_sec=included[0].start_sec,
                end_sec=included[-1].end_sec,
                language=document.language,
                topic=block.topic,
                bible_references=block.bible_references,
                text_original=text_original,
                text_clean=text_clean,
                context_description=block.context_description,
                text_search=text_search,
                text_embedding=text_embedding,
                source_hash=document.source_hash,
                index_version=options.index_version,
                created_at=timestamp,
            )
        )

    result = tuple(drafts)
    reconstruct_segments_without_overlap(document, result)
    return result


def assemble_chunks_from_boundaries(
    document: TranscriptDocument,
    boundaries: Sequence[LlmChunkBoundary],
    options: ChunkingOptions,
    *,
    token_counter: TokenCounter = estimate_subword_tokens,
    created_at: str | None = None,
) -> tuple[ChunkDraft, ...]:
    """Une segmentos sX..sY definidos pelo LLM, aplica trava de teto, overlap 30–60 e prova perda zero."""
    core_specs = _validate_and_convert_llm_boundaries(document, boundaries)
    return _assemble_from_core_specs(
        document,
        core_specs,
        options,
        token_counter=token_counter,
        created_at=created_at,
    )


def _build_deterministic_baseline_specs(
    document: TranscriptDocument,
    options: ChunkingOptions,
    token_counter: TokenCounter,
) -> list[_CoreBlockSpec]:
    """Particiona s1..sN sem LLM visando target_min_tokens..target_max_tokens (somente para baseline)."""
    segments = document.segments
    total = len(segments)
    specs: list[_CoreBlockSpec] = []

    block_start = 1
    current_clean_parts: list[str] = []
    current_tokens = 0

    for seg in segments:
        candidate_parts = [*current_clean_parts, seg.text_clean]
        candidate_clean = " ".join(candidate_parts)
        candidate_body_tokens = token_counter(candidate_clean)
        candidate_emb_tokens = token_counter(
            format_text_embedding(
                video_title=document.video_title,
                topic=document.video_title,
                context_description="",
                text_clean=candidate_clean,
            )
        )

        if current_clean_parts and (
            candidate_body_tokens > options.target_max_tokens
            or candidate_emb_tokens > options.hard_token_ceiling
        ):
            specs.append(
                _CoreBlockSpec(
                    start_idx=block_start,
                    end_idx=seg.index - 1,
                    topic=document.video_title,
                    context_description="",
                    bible_references=(),
                )
            )
            block_start = seg.index
            current_clean_parts = [seg.text_clean]
            current_tokens = token_counter(seg.text_clean)
            continue

        if current_clean_parts and current_tokens >= options.target_min_tokens:
            prev_seg = segments[seg.index - 2]
            gap_sec = seg.start_sec - prev_seg.end_sec
            if gap_sec >= _NATURAL_BREAK_GAP_SEC:
                specs.append(
                    _CoreBlockSpec(
                        start_idx=block_start,
                        end_idx=seg.index - 1,
                        topic=document.video_title,
                        context_description="",
                        bible_references=(),
                    )
                )
                block_start = seg.index
                current_clean_parts = [seg.text_clean]
                current_tokens = token_counter(seg.text_clean)
                continue

        current_clean_parts = candidate_parts
        current_tokens = candidate_body_tokens

    if block_start <= total:
        specs.append(
            _CoreBlockSpec(
                start_idx=block_start,
                end_idx=total,
                topic=document.video_title,
                context_description="",
                bible_references=(),
            )
        )

    return specs


class SermonChunkingService:
    """Serviço de chunking com separação estrita entre baseline determinístico e modo contextual LLM."""

    def __init__(
        self,
        *,
        token_counter: TokenCounter = estimate_subword_tokens,
        boundary_provider: BoundaryProvider | None = None,
        clock: Callable[[], str] | None = None,
    ) -> None:
        self._token_counter = token_counter
        self._boundary_provider = boundary_provider
        self._clock = clock

    @classmethod
    def with_agy(
        cls,
        *,
        cache_dir: Any = None,
        token_counter: TokenCounter = estimate_subword_tokens,
        clock: Callable[[], str] | None = None,
        agy_runner: Any = None,
        cancel_event: Any = None,
        on_batch_progress: Any = None,
        **agy_config_kwargs: Any,
    ) -> SermonChunkingService:
        """Cria o serviço já conectado ao provedor de lotes deslizantes via `agy`."""
        from .llm_chunking import AgyChunkBoundaryProvider, AgyChunkingConfig

        config = AgyChunkingConfig(cache_dir=cache_dir, **agy_config_kwargs)
        provider = AgyChunkBoundaryProvider(
            config,
            token_counter=token_counter,
            agy_runner=agy_runner,
            clock=clock,
            cancel_event=cancel_event,
            on_batch_progress=on_batch_progress,
        )
        return cls(
            token_counter=token_counter,
            boundary_provider=provider,
            clock=clock,
        )

    @property
    def last_telemetry(self) -> Any:
        return getattr(self._boundary_provider, "last_telemetry", None)

    def build_chunks(
        self,
        document: TranscriptDocument,
        options: ChunkingOptions,
    ) -> tuple[ChunkDraft, ...]:
        _validate_chunking_options(options)
        created_at = self._clock() if self._clock is not None else None

        if options.mode == "deterministic_baseline":
            specs = _build_deterministic_baseline_specs(document, options, self._token_counter)
            return _assemble_from_core_specs(
                document,
                specs,
                options,
                token_counter=self._token_counter,
                created_at=created_at,
            )

        if options.mode == "llm_contextual":
            if self._boundary_provider is None:
                raise RuntimeError(
                    "Modo 'llm_contextual' requer provedor de fronteiras via 'agy' (sem fallback silencioso para baseline)."
                )
            boundaries = self._boundary_provider(document, options)
            return assemble_chunks_from_boundaries(
                document,
                boundaries,
                options,
                token_counter=self._token_counter,
                created_at=created_at,
            )

        raise ValueError(f"Modo de chunking desconhecido: '{options.mode}'.")
