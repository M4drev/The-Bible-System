"""Parser WebVTT estrito, limpeza não destrutiva e pré-agrupamento em segmentos s1..sN."""

from __future__ import annotations

from dataclasses import dataclass, field
from html import unescape
import re
from typing import Sequence
import unicodedata

from .contracts import TranscriptSegment

MAX_VTT_BYTES = 16 * 1024 * 1024
TRANSITION_MS = 20

# Padrões WebVTT (W3C): horas opcionais (2+ dígitos), minutos 00-59, segundos 00-59 e milissegundos 000-999.
_TIMESTAMP_RE = re.compile(r"^(?:(\d{2,}):)?([0-5]\d):([0-5]\d)\.(\d{3})$")
_INLINE_TIMESTAMP_RE = re.compile(r"<(?:\d{2,}:)?[0-5]\d:[0-5]\d\.\d{3}>")
_MALFORMED_INLINE_TIME_RE = re.compile(r"<\d[^>]*>")
_MARKUP_RE = re.compile(r"<[^>]*>")

# Limpeza leve e não destrutiva para busca/embedding (sem tocar em text_original).
_ZERO_WIDTH_RE = re.compile(r"[\u200b\u200c\u200d\ufeff]")
_SPEAKER_INLINE_RE = re.compile(r"(?:^|(?<=\s))>>+(?=\s|\w|$)")
_SPEAKER_PREFIX_RE = re.compile(r"^(?:>>+\s*|\-\s+)+")
_NON_VERBAL_TAG_RE = re.compile(
    r"\[\s*(?:música|musica|music|aplausos|applause|palmas|clapping|cheering"
    r"|risos|risadas|riso|risada|laughter|chuckling|giggling"
    r"|silêncio|silencio|silence|pausa"
    r"|ruído|ruido|noise|som|barulho"
    r"|inaudível|inaudivel|inaudible"
    r"|roncando|ronco|snoring"
    r"|tosse|tossindo|cough|coughing"
    r"|suspiro|suspiros|suspirando|sigh|sighing|gasp"
    r"|choro|chorando|crying|sobbing"
    r"|gritos|grito|screaming|shouting"
    r"|assobio|assobios|whistling"
    r"|gemido|gemidos|groan"
    r"|respiração|respiracao|breathing"
    r"|canto|cantando|singing|instrumentos|instrumental)\s*\]"
    r"|\(\s*(?:música|musica|aplausos|risos|risadas|palmas|tosse|choro)\s*\)"
    r"|[♪♫]+",
    re.IGNORECASE,
)
_WHITESPACE_RE = re.compile(r"\s+")
_HAS_SPEECH_CHAR_RE = re.compile(r"[\w]", re.UNICODE)

# Heurísticas determinísticas de pré-agrupamento em unidades candidatas (s1..sN).
_SENTENCE_END_RE = re.compile(r"""[.!?…]+["”'’)\]]*$""")
_ABBREVIATION_END_RE = re.compile(
    r"(?:(?i:\b(?:cap|caps|v|vs|vv|cf|dr|dra|drs|pr|pra|prof|profa|rev|pe|sr|sra|st|sta|sto"
    r"|p|pp|pág|págs|ex|obs|etc|vol|ed|jr|ap|n|nº|a\.c|d\.c))|\b[A-Z])\.$"
)

# Parâmetros do pré-agrupador: une frases cortadas, fecha em pausa (>= 0.4s) ou duração-alvo (>= 8s)
# em fim de frase, e impõe teto seguro em legendas automáticas (ASR) sem pontuação final.
PAUSE_SPLIT_MS = 400
TARGET_SEGMENT_DURATION_MS = 8_000
TARGET_SEGMENT_WORDS = 28
UNPUNCTUATED_PAUSE_SPLIT_MS = 1_500
UNPUNCTUATED_MIN_DURATION_MS = 4_000
UNPUNCTUATED_MIN_WORDS = 12
HARD_SEGMENT_MAX_DURATION_MS = 18_000
HARD_SEGMENT_MAX_WORDS = 45


@dataclass(frozen=True)
class RawVttCue:
    """Cue bruto validado diretamente do arquivo WebVTT (índice 1-based)."""

    cue_index: int
    start_ms: int
    end_ms: int
    raw_text: str


@dataclass
class _NormalizedCaptionUnit:
    start_ms: int
    end_ms: int
    text_original: str
    display_end_ms: int = 0
    raw_line: str = ""
    source_cues: list[int] = field(default_factory=list)

    def __post_init__(self) -> None:
        if self.display_end_ms < self.end_ms:
            self.display_end_ms = self.end_ms


def parse_vtt_timestamp_ms(token: str) -> int:
    """Converte timestamp WebVTT estrito para milissegundos inteiros (>= 0)."""
    match = _TIMESTAMP_RE.match(token.strip())
    if not match:
        raise ValueError(f"Timestamp WebVTT inválido: '{token}'.")
    hours_str, minutes_str, seconds_str, millis_str = match.groups()
    hours = int(hours_str) if hours_str is not None else 0
    minutes = int(minutes_str)
    seconds = int(seconds_str)
    millis = int(millis_str)
    return ((hours * 3600) + (minutes * 60) + seconds) * 1000 + millis


def _parse_timings_line(line: str, block_hint: int) -> tuple[int, int]:
    if "-->" not in line:
        raise ValueError(f"Linha de tempo WebVTT sem '-->' no bloco {block_hint}.")
    parts = line.split("-->")
    if len(parts) != 2:
        raise ValueError(f"Linha de tempo WebVTT ambígua no bloco {block_hint}: '{line}'.")
    lhs, rhs = parts
    start_tokens = lhs.strip().split()
    rhs_tokens = rhs.strip().split()
    if len(start_tokens) != 1 or not rhs_tokens:
        raise ValueError(f"Intervalo de tempo WebVTT malformado no bloco {block_hint}: '{line}'.")
    start_ms = parse_vtt_timestamp_ms(start_tokens[0])
    end_ms = parse_vtt_timestamp_ms(rhs_tokens[0])
    if end_ms <= start_ms:
        raise ValueError(
            f"Intervalo temporal inválido no cue {block_hint}: exige start < end ({start_ms} >= {end_ms})."
        )
    return start_ms, end_ms


def _validate_inline_timestamps(payload: str, cue_index: int) -> None:
    """Valida a sintaxe de timestamps inline WebVTT; desvios de borda do ASR são limitados ao intervalo do cue."""
    for match in _MALFORMED_INLINE_TIME_RE.finditer(payload):
        tag = match.group(0)
        if not _INLINE_TIMESTAMP_RE.fullmatch(tag):
            raise ValueError(f"Timestamp inline inválido '{tag}' no cue {cue_index}.")
        parse_vtt_timestamp_ms(tag[1:-1])


def parse_webvtt_bytes(raw_bytes: bytes) -> tuple[tuple[RawVttCue, ...], str | None]:
    """Lê e valida um arquivo WebVTT em memória, retornando cues ordenados e idioma do cabeçalho."""
    if len(raw_bytes) > MAX_VTT_BYTES:
        raise ValueError("O arquivo VTT ultrapassa o limite máximo permitido de 16 MB.")
    try:
        content = raw_bytes.decode("utf-8-sig", errors="strict")
    except UnicodeDecodeError as error:
        raise ValueError("O arquivo VTT não está codificado em UTF-8 válido.") from error

    normalized = content.replace("\r\n", "\n").replace("\r", "\n")
    lines = normalized.split("\n")
    if not lines:
        raise ValueError("Arquivo WebVTT vazio.")

    first_line = lines[0]
    if not (
        first_line == "WEBVTT"
        or first_line.startswith("WEBVTT ")
        or first_line.startswith("WEBVTT\t")
    ):
        raise ValueError("Cabeçalho WebVTT ausente ou inválido.")

    header_language: str | None = None
    idx = 1
    total_lines = len(lines)
    while idx < total_lines and lines[idx] != "":
        hline = lines[idx]
        if "-->" in hline:
            raise ValueError("Cabeçalho WebVTT inválido: linha de tempo encontrada sem separador em branco.")
        if ":" in hline:
            key, _, val = hline.partition(":")
            if key.strip().lower() == "language" and val.strip():
                header_language = val.strip()
        idx += 1

    cues: list[RawVttCue] = []
    previous_start_ms = -1

    while idx < total_lines:
        while idx < total_lines and lines[idx].strip() == "":
            idx += 1
        if idx >= total_lines:
            break

        head = lines[idx].strip()
        if head == "NOTE" or head.startswith("NOTE ") or head.startswith("NOTE\t"):
            idx += 1
            while idx < total_lines and lines[idx] != "":
                idx += 1
            continue

        if head in ("STYLE", "REGION") or head.startswith(("STYLE ", "STYLE\t", "REGION ", "REGION\t")):
            idx += 1
            while idx < total_lines and lines[idx] != "":
                if "-->" in lines[idx]:
                    raise ValueError(f"Bloco {head.split()[0]} contém marcador '-->' inválido.")
                idx += 1
            continue

        cue_number = len(cues) + 1
        if "-->" in lines[idx]:
            timings_line = lines[idx]
            idx += 1
        else:
            idx += 1
            if idx >= total_lines or lines[idx] == "" or "-->" not in lines[idx]:
                raise ValueError(
                    f"Bloco WebVTT malformado próximo ao cue {cue_number}: timestamp ausente."
                )
            timings_line = lines[idx]
            idx += 1

        start_ms, end_ms = _parse_timings_line(timings_line, cue_number)
        if start_ms < previous_start_ms:
            raise ValueError(
                f"Cue {cue_number} fora de ordem cronológica ({start_ms} ms < {previous_start_ms} ms)."
            )
        previous_start_ms = start_ms

        payload_lines: list[str] = []
        while idx < total_lines and lines[idx] != "":
            if "-->" in lines[idx]:
                raise ValueError(
                    f"Marcador '-->' inesperado dentro do texto do cue {cue_number} (separador ausente)."
                )
            payload_lines.append(lines[idx])
            idx += 1

        payload = "\n".join(payload_lines)
        _validate_inline_timestamps(payload, cue_number)
        cues.append(
            RawVttCue(
                cue_index=cue_number,
                start_ms=start_ms,
                end_ms=end_ms,
                raw_text=payload,
            )
        )

    if not cues:
        raise ValueError("O arquivo WebVTT não contém cues temporizados.")

    return tuple(cues), header_language


def decode_vtt_line(raw_line: str) -> str:
    """Remove tags WebVTT antes de decodificar entidades HTML, preservando literais como &lt;c&gt;."""
    without_tags = _MARKUP_RE.sub("", raw_line)
    decoded = unescape(without_tags).replace("\u00a0", " ")
    return _WHITESPACE_RE.sub(" ", decoded).strip()


def clean_transcript_text(text_original: str) -> str:
    """Normalização leve e não destrutiva para busca/embedding, sem reescrever palavras."""
    normalized = unicodedata.normalize("NFC", text_original)
    normalized = _ZERO_WIDTH_RE.sub("", normalized).replace("\u00a0", " ")
    normalized = _NON_VERBAL_TAG_RE.sub(" ", normalized)
    normalized = _SPEAKER_INLINE_RE.sub(" ", normalized)
    normalized = _SPEAKER_PREFIX_RE.sub("", normalized.strip())
    return _WHITESPACE_RE.sub(" ", normalized).strip()


def _deduplicate_rolling_cues(cues: Sequence[RawVttCue]) -> list[_NormalizedCaptionUnit]:
    """Desfaz o roll-up progressivo de legendas automáticas do YouTube sem inflar end_ms da linha congelada."""
    rolling = any(_INLINE_TIMESTAMP_RE.search(cue.raw_text) for cue in cues)
    output: list[_NormalizedCaptionUnit] = []
    active: list[int] = []

    for cue in cues:
        if not rolling:
            lines = [decode_vtt_line(line) for line in cue.raw_text.splitlines()]
            joined = " ".join(line for line in lines if line)
            if joined:
                output.append(
                    _NormalizedCaptionUnit(
                        start_ms=cue.start_ms,
                        end_ms=cue.end_ms,
                        display_end_ms=cue.end_ms,
                        text_original=joined,
                        raw_line=cue.raw_text,
                        source_cues=[cue.cue_index],
                    )
                )
            continue

        non_empty_raw = [line for line in cue.raw_text.splitlines() if line.strip()]
        current_active: list[int] = []
        used: set[int] = set()
        is_transition_cue = len(non_empty_raw) == 1 and (cue.end_ms - cue.start_ms) <= TRANSITION_MS

        for raw_line in non_empty_raw:
            text = decode_vtt_line(raw_line)
            if not text:
                continue
            matched: int | None = None
            has_inline_time = bool(_INLINE_TIMESTAMP_RE.search(raw_line))
            carryover = (not has_inline_time) and (len(non_empty_raw) > 1 or is_transition_cue)
            if carryover:
                candidates = reversed(active) if len(non_empty_raw) == 1 else active
                for candidate_idx in candidates:
                    prior = output[candidate_idx]
                    if (
                        candidate_idx not in used
                        and prior.text_original == text
                        and prior.display_end_ms >= cue.start_ms
                    ):
                        matched = candidate_idx
                        break

            if matched is None:
                matched = len(output)
                output.append(
                    _NormalizedCaptionUnit(
                        start_ms=cue.start_ms,
                        end_ms=cue.end_ms,
                        display_end_ms=cue.end_ms,
                        text_original=text,
                        raw_line=raw_line,
                        source_cues=[cue.cue_index],
                    )
                )
            else:
                output[matched].display_end_ms = max(output[matched].display_end_ms, cue.end_ms)
                if is_transition_cue:
                    output[matched].end_ms = max(output[matched].end_ms, cue.end_ms)
                    if cue.cue_index not in output[matched].source_cues:
                        output[matched].source_cues.append(cue.cue_index)

            used.add(matched)
            current_active.append(matched)

        active = current_active

    return output


def _split_units_at_inline_sentence_boundaries(
    units: Sequence[_NormalizedCaptionUnit],
) -> list[_NormalizedCaptionUnit]:
    """Divide linhas visuais do YouTube em fins de frase internos usando somente timestamps inline reais da fonte."""
    result: list[_NormalizedCaptionUnit] = []

    for unit in units:
        if not unit.raw_line or not _INLINE_TIMESTAMP_RE.search(unit.raw_line):
            result.append(unit)
            continue

        matches = list(_INLINE_TIMESTAMP_RE.finditer(unit.raw_line))
        if not matches:
            result.append(unit)
            continue

        atoms: list[tuple[int, str]] = []
        cursor = 0
        current_onset = unit.start_ms
        word_boundary_safe = True

        for match in matches:
            left_without_tags = _MARKUP_RE.sub("", unit.raw_line[: match.start()])
            right_without_tags = _MARKUP_RE.sub("", unit.raw_line[match.end() :])
            if (
                left_without_tags
                and right_without_tags
                and not (left_without_tags[-1].isspace() or right_without_tags[0].isspace())
            ):
                word_boundary_safe = False
                break

            piece_text = decode_vtt_line(unit.raw_line[cursor : match.start()])
            if piece_text:
                atoms.append((current_onset, piece_text))

            parsed_ms = parse_vtt_timestamp_ms(match.group(0)[1:-1])
            current_onset = min(max(parsed_ms, current_onset), unit.end_ms)
            cursor = match.end()

        if not word_boundary_safe:
            result.append(unit)
            continue

        tail_text = decode_vtt_line(unit.raw_line[cursor:])
        if tail_text:
            atoms.append((current_onset, tail_text))

        if len(atoms) <= 1 or " ".join(text for _, text in atoms) != unit.text_original:
            result.append(unit)
            continue

        sub_units: list[_NormalizedCaptionUnit] = []
        sub_start = unit.start_ms
        sub_words: list[str] = []

        for idx, (onset_ms, piece_text) in enumerate(atoms):
            if not sub_words:
                sub_start = onset_ms
            sub_words.append(piece_text)

            if idx == len(atoms) - 1:
                sub_units.append(
                    _NormalizedCaptionUnit(
                        start_ms=sub_start,
                        end_ms=unit.end_ms,
                        display_end_ms=unit.display_end_ms,
                        text_original=" ".join(sub_words),
                        source_cues=list(unit.source_cues),
                    )
                )
                sub_words = []
                continue

            joined_so_far = " ".join(sub_words)
            cleaned_so_far = clean_transcript_text(joined_so_far)
            remaining_clean = clean_transcript_text(
                " ".join(text for _, text in atoms[idx + 1 :])
            )
            next_onset = atoms[idx + 1][0]

            if (
                sub_start < next_onset < unit.end_ms
                and cleaned_so_far
                and _SENTENCE_END_RE.search(cleaned_so_far)
                and not _ABBREVIATION_END_RE.search(cleaned_so_far)
                and remaining_clean
                and _HAS_SPEECH_CHAR_RE.search(remaining_clean)
            ):
                sub_units.append(
                    _NormalizedCaptionUnit(
                        start_ms=sub_start,
                        end_ms=next_onset,
                        display_end_ms=unit.display_end_ms,
                        text_original=joined_so_far,
                        source_cues=list(unit.source_cues),
                    )
                )
                sub_words = []

        if " ".join(sub.text_original for sub in sub_units) == unit.text_original:
            result.extend(sub_units)
        else:
            result.append(unit)

    return result


def _ends_complete_sentence(clean_text: str, gap_ms: int) -> bool:
    stripped = clean_text.strip()
    if not _SENTENCE_END_RE.search(stripped):
        return False
    if gap_ms < PAUSE_SPLIT_MS and _ABBREVIATION_END_RE.search(stripped):
        return False
    return True


def _should_close_segment(
    *,
    duration_ms: int,
    word_count: int,
    last_clean_unit: str,
    gap_ms: int,
) -> bool:
    if _ends_complete_sentence(last_clean_unit, gap_ms):
        if gap_ms >= PAUSE_SPLIT_MS:
            return True
        if duration_ms >= TARGET_SEGMENT_DURATION_MS or word_count >= TARGET_SEGMENT_WORDS:
            return True
        return False

    # Sem pontuação final (comum em ASR do YouTube): corta em pausas longas ou no teto seguro.
    if gap_ms >= UNPUNCTUATED_PAUSE_SPLIT_MS and (
        duration_ms >= UNPUNCTUATED_MIN_DURATION_MS or word_count >= UNPUNCTUATED_MIN_WORDS
    ):
        return True
    if duration_ms >= HARD_SEGMENT_MAX_DURATION_MS or word_count >= HARD_SEGMENT_MAX_WORDS:
        return True
    return False


def group_cues_into_segments(
    cues: Sequence[RawVttCue],
    *,
    video_id: str,
    language: str | None,
) -> tuple[TranscriptSegment, ...]:
    """Pré-agrupa micro-legendas em segmentos numerados (s1..sN) preservando original e tempos."""
    units = _split_units_at_inline_sentence_boundaries(_deduplicate_rolling_cues(cues))

    # Filtra unidades puramente não-verbais (ex.: apenas "[Música]" ou "♪") antes de numerar s1..sN.
    speech_units: list[tuple[_NormalizedCaptionUnit, str]] = []
    for unit in units:
        cleaned = clean_transcript_text(unit.text_original)
        if cleaned and _HAS_SPEECH_CHAR_RE.search(cleaned):
            speech_units.append((unit, cleaned))

    if not speech_units:
        raise ValueError("O VTT não contém fala transcrita aproveitável.")

    segments: list[TranscriptSegment] = []
    buf_start_ms = speech_units[0][0].start_ms
    buf_end_ms = speech_units[0][0].end_ms
    buf_orig: list[str] = []
    buf_clean: list[str] = []
    buf_cues: set[int] = set()

    def flush_buffer() -> None:
        seg_idx = len(segments) + 1
        text_orig = " ".join(buf_orig)
        text_cln = " ".join(buf_clean)
        segments.append(
            TranscriptSegment(
                segment_id=f"s{seg_idx}",
                video_id=video_id,
                index=seg_idx,
                start_sec=round(buf_start_ms / 1000.0, 3),
                end_sec=round(buf_end_ms / 1000.0, 3),
                text_original=text_orig,
                text_clean=text_cln,
                language=language,
                source_cue_indices=tuple(sorted(buf_cues)),
            )
        )

    total = len(speech_units)
    for pos, (unit, cleaned) in enumerate(speech_units):
        if not buf_orig:
            buf_start_ms = unit.start_ms
            buf_end_ms = unit.end_ms
        else:
            buf_end_ms = max(buf_end_ms, unit.end_ms)

        buf_orig.append(unit.text_original)
        buf_clean.append(cleaned)
        buf_cues.update(unit.source_cues)

        is_last = pos == total - 1
        if is_last:
            flush_buffer()
            break

        next_unit = speech_units[pos + 1][0]
        gap_ms = max(0, next_unit.start_ms - buf_end_ms)
        duration_ms = buf_end_ms - buf_start_ms
        word_count = sum(len(part.split()) for part in buf_clean)

        if _should_close_segment(
            duration_ms=duration_ms,
            word_count=word_count,
            last_clean_unit=cleaned,
            gap_ms=gap_ms,
        ):
            flush_buffer()
            buf_orig = []
            buf_clean = []
            buf_cues = set()

    return tuple(segments)


def parse_vtt_to_segments(
    raw_bytes: bytes,
    *,
    video_id: str,
    language: str | None = None,
) -> tuple[tuple[TranscriptSegment, ...], str | None]:
    """Pipeline direto de bytes WebVTT para segmentos s1..sN verificados e idioma detectado."""
    cues, header_lang = parse_webvtt_bytes(raw_bytes)
    effective_lang = language if (language and language.strip()) else header_lang
    segments = group_cues_into_segments(cues, video_id=video_id, language=effective_lang)
    return segments, effective_lang
