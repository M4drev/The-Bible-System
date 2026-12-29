"""Chunking semântico, contextualização (~30–60 tokens) e referências bíblicas USFM em lotes deslizantes via `agy`."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import re
import threading
import time
from typing import Any, Callable, Mapping, Sequence

from .agy_client import AgyCliError, AgyEnvelope, RagOperationCancelled, run_agy_headless
from .batch_cache import (
    EMPTY_TOKEN_USAGE,
    ChunkingBatchCache,
    ChunkingTelemetry,
    add_token_usage,
    compute_batch_hash,
    compute_chunking_schema_sha256,
)
from .bible_canon import normalize_and_filter_bible_references
from .chunking import TokenCounter, estimate_subword_tokens
from .contracts import (
    LlmChunkBoundary,
    TranscriptDocument,
    TranscriptSegment,
    parse_segment_number,
)
from .ports import ChunkingOptions

CHUNKING_PROMPT_VERSION = "t18-lumber-v1"
DEFAULT_CHUNKING_AGY_MODEL = "gemini-helium-high"
_WHITESPACE_RE = re.compile(r"\s+")

AgyPromptRunner = Callable[[str], AgyEnvelope]


class BatchValidationError(ValueError):
    """Violação determinística de continuidade, limites ou formato na saída de um lote do LLM."""


class SermonChunkingError(RuntimeError):
    """Falha explícita e retomável na etapa de chunking via `agy` (sem fallback silencioso)."""

    def __init__(
        self,
        message: str,
        *,
        video_id: str,
        batch_index: int,
        batch_start_id: str,
        batch_end_id: str,
        completed_batches: int,
        attempts: int,
    ) -> None:
        super().__init__(message)
        self.video_id = video_id
        self.batch_index = batch_index
        self.batch_start_id = batch_start_id
        self.batch_end_id = batch_end_id
        self.completed_batches = completed_batches
        self.attempts = attempts


def _collapse_spaces(value: str) -> str:
    return _WHITESPACE_RE.sub(" ", value).strip()


def build_chunking_batch_prompt(
    *,
    document: TranscriptDocument,
    target_segments: Sequence[TranscriptSegment],
    context_segments: Sequence[TranscriptSegment],
    previous_topic: str | None,
    options: ChunkingOptions,
    context_target_min_tokens: int = 30,
    context_target_max_tokens: int = 60,
    correction_feedback: str | None = None,
) -> str:
    """Constrói o prompt determinístico de um lote deslizante numerado (*LumberChunker*)."""
    if not target_segments:
        raise ValueError("target_segments não pode ser vazio ao montar prompt do lote.")

    first_id = target_segments[0].segment_id
    last_id = target_segments[-1].segment_id

    lines: list[str] = [
        "MODO ESTRITO DE EXTRAÇÃO JSON (HEADLESS):",
        "- NÃO chame nenhuma ferramenta, NÃO leia arquivos e NÃO execute comandos.",
        "- Analise somente os segmentos fornecidos abaixo e retorne diretamente o JSON exigido pelo schema.",
        "",
        "TAREFA:",
        "Agrupar os segmentos numerados deste lote em subtópicos ou argumentos autocontidos da pregação, "
        "gerar um título curto de tópico, uma descrição contextual factual curta e extrair referências bíblicas reais.",
        "",
        "METADADOS DA GRAVAÇÃO:",
        f"- video_id: {document.video_id}",
        f"- video_title: {document.video_title}",
        f"- preacher_name: {document.preacher_name}",
        f"- language: {document.language}",
        "",
        "REGRAS OBRIGATÓRIAS DE FRONTEIRAS E COBERTURA:",
        f"1. Cobertura exata e contígua de {first_id} até {last_id}:",
        f"   - O primeiro chunk DEVE ter segment_start_id = \"{first_id}\".",
        "   - Cada chunk seguinte DEVE começar exatamente no próximo segmento após o anterior (ex.: após s4 vem s5).",
        f"   - O último chunk DEVE ter segment_end_id = \"{last_id}\".",
        "   - Proibido deixar lacunas, sobrepor chunks, inverter IDs ou incluir segmentos do contexto anterior somente-leitura.",
        f"2. Tamanho-alvo de cada chunk: agrupe ideias completas visando cerca de {options.target_min_tokens} a "
        f"{options.target_max_tokens} tokens de fala por chunk (pode ser menor se o lote total for curto ou na conclusão natural de um argumento). "
        "Corte apenas onde muda o subtópico, argumento ou aplicação.",
        "3. Campos de cada chunk:",
        "   - topic: título conciso e específico do argumento (4 a 14 palavras).",
        f"   - context_description: resumo contextual factual e enxuto com cerca de {context_target_min_tokens} a "
        f"{context_target_max_tokens} tokens (1 a 2 frases curtas, NUNCA mais que 85 tokens), situando o trecho na pregação "
        "e resolvendo sujeitos/referências implícitas. NÃO gere listas de palavras-chave e NÃO invente informações fora da fala.",
        "   - boundary_reason: justificativa curta (1 frase) da fronteira escolhida.",
        "   - bible_references: lista [] se não houver passagem bíblica clara. Quando houver:",
        "     * book_id: código USFM de 3 letras (ex.: GEN, PSA, PRO, ISA, MAT, MRK, LUK, JHN, ACT, ROM, 1CO, 2CO, GAL, EPH, PHP, COL, HEB, JAS, 1PE, 1JN, REV).",
        "     * chapter: número inteiro do capítulo existente no livro.",
        "     * verse_start e verse_end: inteiros reais do capítulo (para 1 único versículo, repita o mesmo número nos dois; para capítulo inteiro sem versículos específicos, use null em ambos).",
        "     * label: rótulo em português (ex.: \"Lucas 15:17-20\", \"João 3:16\", \"Romanos 8\").",
        "     * mention_type: \"explicit\" quando citado/lido diretamente, ou \"thematic\" quando o ensino expõe inequivocamente a passagem.",
    ]

    if correction_feedback:
        lines.extend([
            "",
            "[CORREÇÃO OBRIGATÓRIA DA TENTATIVA ANTERIOR — CORRIJA EXATAMENTE ESTE ERRO]:",
            correction_feedback.strip(),
        ])

    if context_segments or previous_topic:
        lines.extend([
            "",
            "[CONTEXTO ANTERIOR JÁ FECHADO — SOMENTE LEITURA, PROIBIDO INCLUIR NOS CHUNKS]:",
        ])
        if previous_topic:
            lines.append(f"Último subtópico fechado: {previous_topic}")
        for seg in context_segments:
            lines.append(
                f"({seg.segment_id} | {seg.start_sec:.1f}s-{seg.end_sec:.1f}s) {seg.text_clean}"
            )

    lines.extend([
        "",
        f"[SEGMENTOS-ALVO DESTE LOTE — COBRIR INTEGRALMENTE DE {first_id} ATÉ {last_id}]:",
    ])
    for seg in target_segments:
        lines.append(
            f"[{seg.segment_id} | {seg.start_sec:.1f}s-{seg.end_sec:.1f}s] {seg.text_clean}"
        )

    return "\n".join(lines)


def validate_and_normalize_batch_output(
    structured_output: Mapping[str, Any],
    *,
    batch_start_idx: int,
    batch_end_idx: int,
    token_counter: TokenCounter = estimate_subword_tokens,
    context_min_tokens: int = 6,
    context_max_tokens: int = 110,
    topic_max_chars: int = 180,
    require_blivre_coverage: bool = False,
) -> tuple[tuple[LlmChunkBoundary, ...], tuple[str, ...]]:
    """Valida cobertura contígua sA..sB, comprimento de contexto e passagens bíblicas no cânon."""
    raw_chunks = structured_output.get("chunks")
    if not isinstance(raw_chunks, list) or not raw_chunks:
        raise BatchValidationError("O campo 'chunks' deve ser uma lista não vazia.")

    expected_start = batch_start_idx
    boundaries: list[LlmChunkBoundary] = []
    all_discarded: list[str] = []

    for pos, raw_chunk in enumerate(raw_chunks, 1):
        if not isinstance(raw_chunk, Mapping):
            raise BatchValidationError(f"Chunk #{pos} inválido: esperado objeto JSON.")

        raw_start_id = raw_chunk.get("segment_start_id")
        raw_end_id = raw_chunk.get("segment_end_id")
        if not isinstance(raw_start_id, str) or not isinstance(raw_end_id, str):
            raise BatchValidationError(
                f"Chunk #{pos} sem segment_start_id/segment_end_id válidos."
            )

        try:
            start_idx = parse_segment_number(raw_start_id)
            end_idx = parse_segment_number(raw_end_id)
        except ValueError as err:
            raise BatchValidationError(f"Chunk #{pos} com ID de segmento inválido: {err}") from err

        if start_idx != expected_start:
            if start_idx < batch_start_idx:
                raise BatchValidationError(
                    f"Chunk #{pos} iniciou em 's{start_idx}', invadindo segmentos anteriores ao lote ('s{batch_start_idx}')."
                )
            if start_idx > expected_start:
                raise BatchValidationError(
                    f"Lacuna detectada no chunk #{pos}: esperado início em 's{expected_start}', recebido 's{start_idx}'."
                )
            raise BatchValidationError(
                f"Sobreposição detectada no chunk #{pos}: esperado início em 's{expected_start}', recebido 's{start_idx}'."
            )

        if end_idx < start_idx:
            raise BatchValidationError(
                f"Chunk #{pos} com intervalo invertido: 's{start_idx}'..'s{end_idx}'."
            )
        if end_idx > batch_end_idx:
            raise BatchValidationError(
                f"Chunk #{pos} terminou em 's{end_idx}', além do limite deste lote ('s{batch_end_idx}')."
            )

        raw_topic = raw_chunk.get("topic")
        if not isinstance(raw_topic, str) or not _collapse_spaces(raw_topic):
            raise BatchValidationError(f"Chunk #{pos} ('s{start_idx}'..'s{end_idx}') com 'topic' vazio.")
        topic = _collapse_spaces(raw_topic)
        if len(topic) > topic_max_chars:
            raise BatchValidationError(
                f"Chunk #{pos} com 'topic' excessivamente longo ({len(topic)} caracteres; máximo {topic_max_chars})."
            )

        raw_ctx = raw_chunk.get("context_description")
        if not isinstance(raw_ctx, str) or not _collapse_spaces(raw_ctx):
            raise BatchValidationError(
                f"Chunk #{pos} ('s{start_idx}'..'s{end_idx}') com 'context_description' vazia."
            )
        context_description = _collapse_spaces(raw_ctx)
        ctx_tokens = token_counter(context_description)
        if ctx_tokens < context_min_tokens:
            raise BatchValidationError(
                f"Chunk #{pos} ('s{start_idx}'..'s{end_idx}') com 'context_description' curta demais "
                f"({ctx_tokens} tokens; mínimo {context_min_tokens}, alvo 30–60 tokens)."
            )
        if ctx_tokens > context_max_tokens:
            raise BatchValidationError(
                f"Chunk #{pos} ('s{start_idx}'..'s{end_idx}') com 'context_description' longa demais "
                f"({ctx_tokens} tokens; máximo permitido {context_max_tokens}, alvo 30–60 tokens)."
            )

        raw_reason = raw_chunk.get("boundary_reason")
        boundary_reason: str | None = None
        if raw_reason is not None:
            if not isinstance(raw_reason, str) or not _collapse_spaces(raw_reason):
                raise BatchValidationError(f"Chunk #{pos} com 'boundary_reason' vazio.")
            boundary_reason = _collapse_spaces(raw_reason)

        raw_refs = raw_chunk.get("bible_references", [])
        if not isinstance(raw_refs, list):
            raise BatchValidationError(f"Chunk #{pos} com 'bible_references' inválido (esperado lista).")
        valid_refs, discarded_refs = normalize_and_filter_bible_references(
            raw_refs,
            require_blivre_coverage=require_blivre_coverage,
        )
        for reason in discarded_refs:
            all_discarded.append(f"s{start_idx}..s{end_idx}: {reason}")

        boundaries.append(
            LlmChunkBoundary(
                segment_start_id=f"s{start_idx}",
                segment_end_id=f"s{end_idx}",
                topic=topic,
                context_description=context_description,
                bible_references=valid_refs,
                boundary_reason=boundary_reason,
            )
        )
        expected_start = end_idx + 1

    if expected_start - 1 != batch_end_idx:
        raise BatchValidationError(
            f"Cobertura incompleta do lote: terminou em 's{expected_start - 1}', mas deveria cobrir até 's{batch_end_idx}'."
        )

    return tuple(boundaries), tuple(all_discarded)


def select_sliding_batch_end_idx(
    segments: Sequence[TranscriptSegment],
    cursor_idx: int,
    *,
    batch_target_tokens: int,
    max_batch_segments: int,
    min_tail_tokens: int,
    token_counter: TokenCounter,
) -> int:
    """Escolhe o último segmento (1-indexado) do lote atual evitando micro-lote residual no final."""
    total = len(segments)
    if cursor_idx < 1 or cursor_idx > total:
        raise ValueError(f"cursor_idx fora do intervalo válido 1..{total}: {cursor_idx}")

    acc_tokens = 0
    end_idx = cursor_idx

    for idx in range(cursor_idx, total + 1):
        seg_tokens = max(1, token_counter(segments[idx - 1].text_clean))
        count_in_batch = idx - cursor_idx + 1
        if count_in_batch > 1 and (
            acc_tokens + seg_tokens > batch_target_tokens or count_in_batch > max_batch_segments
        ):
            break
        acc_tokens += seg_tokens
        end_idx = idx

    if end_idx < total:
        remaining_count = total - end_idx
        remaining_tokens = sum(
            max(1, token_counter(s.text_clean)) for s in segments[end_idx:]
        )
        if remaining_tokens < min_tail_tokens and (
            (end_idx - cursor_idx + 1 + remaining_count) <= max_batch_segments + 12
        ):
            end_idx = total

    return end_idx


@dataclass(frozen=True)
class AgyChunkingConfig:
    cache_dir: Path | None = None
    batch_target_tokens: int = 1800
    max_batch_segments: int = 50
    context_window_segments: int = 3
    context_min_tokens: int = 6
    context_max_tokens: int = 110
    require_blivre_coverage: bool = False
    timeout_seconds: int = 90
    max_retries: int = 2
    retry_backoff_seconds: float = 1.0
    max_concurrency: int = 1
    agy_executable: str = "agy"
    effort: str | None = "high"
    model: str | None = DEFAULT_CHUNKING_AGY_MODEL
    prompt_version: str = CHUNKING_PROMPT_VERSION

    def __post_init__(self) -> None:
        if self.batch_target_tokens < 50:
            raise ValueError("batch_target_tokens deve ser >= 50.")
        if self.max_batch_segments < 2:
            raise ValueError("max_batch_segments deve ser >= 2.")
        if self.context_window_segments < 0:
            raise ValueError("context_window_segments deve ser >= 0.")
        if self.context_min_tokens < 1 or self.context_max_tokens < self.context_min_tokens:
            raise ValueError("Faixa context_min_tokens..context_max_tokens inválida.")
        if self.timeout_seconds < 1:
            raise ValueError("timeout_seconds deve ser >= 1.")
        if self.max_retries < 0:
            raise ValueError("max_retries deve ser >= 0.")
        if self.retry_backoff_seconds < 0:
            raise ValueError("retry_backoff_seconds deve ser >= 0.")
        if self.max_concurrency < 1:
            raise ValueError("max_concurrency deve ser >= 1.")


class AgyChunkBoundaryProvider:
    """Provedor de fronteiras semânticas via `agy` com janela deslizante, cache atômico e retries."""

    def __init__(
        self,
        config: AgyChunkingConfig | None = None,
        *,
        token_counter: TokenCounter = estimate_subword_tokens,
        agy_runner: AgyPromptRunner | None = None,
        sleep_fn: Callable[[float], None] = time.sleep,
        clock: Callable[[], str] | None = None,
        cancel_event: threading.Event | None = None,
        on_batch_progress: Callable[[int, int, int, int], None] | None = None,
    ) -> None:
        self._config = config or AgyChunkingConfig()
        self._token_counter = token_counter
        self._agy_runner = agy_runner
        self._sleep_fn = sleep_fn
        self._clock = clock
        self._cancel_event = cancel_event
        self._on_batch_progress = on_batch_progress
        self._cache = ChunkingBatchCache(self._config.cache_dir)
        self._semaphore = threading.BoundedSemaphore(self._config.max_concurrency)
        self._schema_sha256 = compute_chunking_schema_sha256()
        self._last_telemetry: ChunkingTelemetry | None = None

    @property
    def config(self) -> AgyChunkingConfig:
        return self._config

    @property
    def last_telemetry(self) -> ChunkingTelemetry | None:
        return self._last_telemetry

    def _check_cancelled(self) -> None:
        if self._cancel_event is not None and self._cancel_event.is_set():
            raise RagOperationCancelled("Segmentação via 'agy' cancelada.")

    def _invoke_agy(self, prompt: str) -> AgyEnvelope:
        self._check_cancelled()
        with self._semaphore:
            self._check_cancelled()
            if self._agy_runner is not None:
                envelope = self._agy_runner(prompt)
                self._check_cancelled()
                return envelope
            return run_agy_headless(
                prompt,
                "chunking",
                timeout_seconds=self._config.timeout_seconds,
                agy_executable=self._config.agy_executable,
                effort=self._config.effort,
                model=self._config.model,
                sandbox=True,
                isolate_cwd=True,
                cancel_event=self._cancel_event,
            )

    def _validate_cached_boundaries(
        self,
        boundaries: Sequence[LlmChunkBoundary],
        batch_start_idx: int,
        batch_end_idx: int,
    ) -> bool:
        if not boundaries:
            return False
        expected = batch_start_idx
        for b in boundaries:
            s_idx = parse_segment_number(b.segment_start_id)
            e_idx = parse_segment_number(b.segment_end_id)
            if s_idx != expected or e_idx < s_idx or e_idx > batch_end_idx:
                return False
            ctx_toks = self._token_counter(b.context_description)
            if ctx_toks < self._config.context_min_tokens or ctx_toks > self._config.context_max_tokens:
                return False
            expected = e_idx + 1
        return expected - 1 == batch_end_idx

    def extract_boundaries_with_telemetry(
        self,
        document: TranscriptDocument,
        options: ChunkingOptions,
    ) -> tuple[tuple[LlmChunkBoundary, ...], ChunkingTelemetry]:
        started = time.perf_counter()
        segments = document.segments
        total_segments = len(segments)
        effective_batch_tokens = self._config.batch_target_tokens

        confirmed: list[LlmChunkBoundary] = []
        discarded_all: list[str] = []
        usage_acc = EMPTY_TOKEN_USAGE
        batches_total = 0
        cache_hits = 0
        agy_calls = 0
        retries_total = 0

        cursor_idx = 1
        while cursor_idx <= total_segments:
            self._check_cancelled()
            batches_total += 1
            end_idx = select_sliding_batch_end_idx(
                segments,
                cursor_idx,
                batch_target_tokens=effective_batch_tokens,
                max_batch_segments=self._config.max_batch_segments,
                min_tail_tokens=options.target_min_tokens,
                token_counter=self._token_counter,
            )
            if self._on_batch_progress is not None:
                self._on_batch_progress(batches_total, cursor_idx, end_idx, total_segments)

            ctx_count = self._config.context_window_segments
            ctx_start = max(1, cursor_idx - ctx_count)
            context_segments = segments[ctx_start - 1 : cursor_idx - 1] if ctx_count > 0 else ()
            previous_topic = confirmed[-1].topic if confirmed else None
            target_segments = segments[cursor_idx - 1 : end_idx]

            batch_hash = compute_batch_hash(
                prompt_version=self._config.prompt_version,
                schema_sha256=self._schema_sha256,
                video_id=document.video_id,
                video_title=document.video_title,
                preacher_name=document.preacher_name,
                language=document.language,
                target_min_tokens=options.target_min_tokens,
                target_max_tokens=options.target_max_tokens,
                context_max_tokens=self._config.context_max_tokens,
                require_blivre_coverage=self._config.require_blivre_coverage,
                previous_topic=previous_topic,
                context_segments=context_segments,
                target_segments=target_segments,
            )

            batch_boundaries: tuple[LlmChunkBoundary, ...] | None = None
            cached = self._cache.load(document.video_id, batch_hash)
            if cached is not None and self._validate_cached_boundaries(
                cached.boundaries, cursor_idx, end_idx
            ):
                cache_hits += 1
                batch_boundaries = cached.boundaries
                discarded_all.extend(cached.discarded_references)

            if batch_boundaries is None:
                max_attempts = 1 + self._config.max_retries
                correction_feedback: str | None = None
                last_error: Exception | None = None

                for attempt in range(1, max_attempts + 1):
                    prompt = build_chunking_batch_prompt(
                        document=document,
                        target_segments=target_segments,
                        context_segments=context_segments,
                        previous_topic=previous_topic,
                        options=options,
                        correction_feedback=correction_feedback,
                    )
                    agy_calls += 1
                    try:
                        envelope = self._invoke_agy(prompt)
                        usage_acc = add_token_usage(usage_acc, envelope.usage)
                        validated_boundaries, batch_discarded = validate_and_normalize_batch_output(
                            envelope.structured_output,
                            batch_start_idx=cursor_idx,
                            batch_end_idx=end_idx,
                            token_counter=self._token_counter,
                            context_min_tokens=self._config.context_min_tokens,
                            context_max_tokens=self._config.context_max_tokens,
                            require_blivre_coverage=self._config.require_blivre_coverage,
                        )
                        saved_at = self._clock() if self._clock is not None else None
                        self._cache.save(
                            video_id=document.video_id,
                            batch_hash=batch_hash,
                            batch_start_id=f"s{cursor_idx}",
                            batch_end_id=f"s{end_idx}",
                            boundaries=validated_boundaries,
                            discarded_references=batch_discarded,
                            usage=envelope.usage,
                            saved_at=saved_at,
                        )
                        batch_boundaries = validated_boundaries
                        discarded_all.extend(batch_discarded)
                        break
                    except (AgyCliError, BatchValidationError) as err:
                        self._check_cancelled()
                        last_error = err
                        if attempt < max_attempts:
                            retries_total += 1
                            if isinstance(err, BatchValidationError) or "violou o schema" in str(err):
                                correction_feedback = str(err)
                            else:
                                correction_feedback = None
                            if self._config.retry_backoff_seconds > 0:
                                delay = self._config.retry_backoff_seconds * attempt
                                if self._cancel_event is not None:
                                    if self._cancel_event.wait(delay):
                                        raise RagOperationCancelled("Segmentação via 'agy' cancelada.") from err
                                else:
                                    self._sleep_fn(delay)

                if batch_boundaries is None:
                    completed_batches = batches_total - 1
                    raise SermonChunkingError(
                        f"Falha explícita no chunking via 'agy' para video_id='{document.video_id}' "
                        f"no lote #{batches_total} (s{cursor_idx}..s{end_idx}) após {max_attempts} tentativa(s) "
                        f"({completed_batches} lote(s) anterior(es) preservado(s) em cache; sem fallback silencioso): "
                        f"{last_error}",
                        video_id=document.video_id,
                        batch_index=batches_total,
                        batch_start_id=f"s{cursor_idx}",
                        batch_end_id=f"s{end_idx}",
                        completed_batches=completed_batches,
                        attempts=max_attempts,
                    ) from last_error

            assert batch_boundaries is not None
            if end_idx >= total_segments or len(batch_boundaries) == 1:
                confirmed.extend(batch_boundaries)
                cursor_idx = end_idx + 1
            else:
                confirmed.extend(batch_boundaries[:-1])
                carry_over = batch_boundaries[-1]
                next_cursor = parse_segment_number(carry_over.segment_start_id)
                if next_cursor <= cursor_idx:
                    confirmed.append(carry_over)
                    cursor_idx = end_idx + 1
                else:
                    cursor_idx = next_cursor

        elapsed_ms = round((time.perf_counter() - started) * 1000.0, 3)
        telemetry = ChunkingTelemetry(
            video_id=document.video_id,
            batches_total=batches_total,
            cache_hits=cache_hits,
            agy_calls=agy_calls,
            retries=retries_total,
            discarded_references=tuple(discarded_all),
            duration_ms=elapsed_ms,
            usage=usage_acc,
        )
        self._last_telemetry = telemetry
        return tuple(confirmed), telemetry

    def __call__(
        self,
        document: TranscriptDocument,
        options: ChunkingOptions,
    ) -> tuple[LlmChunkBoundary, ...]:
        boundaries, _ = self.extract_boundaries_with_telemetry(document, options)
        return boundaries
