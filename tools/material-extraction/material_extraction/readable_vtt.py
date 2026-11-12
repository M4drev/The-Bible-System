"""Deriva um VTT de leitura do original, com vínculo verificável entre os cues."""

import argparse
from dataclasses import dataclass, field
from html import unescape
import io
import json
import os
from pathlib import Path
import re

from .storage import file_digest

INLINE_TIMESTAMP = re.compile(r"<(?:\d+:)?\d{2}:\d{2}\.\d{3}>")
MARKUP = re.compile(r"<[^>]*>")
TRANSFORMATION = {"name": "youtube-vtt-readable", "version": 1}
# O parser WebVTT do yt-dlp representa tempos no relógio MPEG de 90 kHz.
TICKS_PER_MS = 90
TRANSITION_MS = 20


@dataclass
class ReadableCue:
    start: int
    end: int
    text: str
    source_cues: list[int] = field(default_factory=list)


def plain_text(text: str) -> str:
    # Decodificar entidades depois das tags preserva, por exemplo, &lt;c&gt; literal.
    return unescape(MARKUP.sub("", text)).strip()


def normalize_cues(cues, check):
    rolling = any(INLINE_TIMESTAMP.search(cue.text) for cue in cues)
    output = []
    active = []
    previous_start = -1
    for source_index, cue in enumerate(cues, 1):
        check()
        if cue.start < previous_start or cue.end <= cue.start:
            raise ValueError(f"Intervalo inválido ou fora de ordem no cue {source_index}.")
        previous_start = cue.start
        if not rolling:
            text = "\n".join(plain_text(line) for line in cue.text.splitlines()).strip()
            if text:
                output.append(ReadableCue(cue.start, cue.end, text, [source_index]))
            continue
        lines = [line for line in cue.text.splitlines() if line.strip()]
        current = []
        used = set()
        for line in lines:
            text = plain_text(line)
            if not text:
                continue
            matched = None
            # Uma palavra com novo tempo é uma nova ocorrência, mesmo se o texto repetir.
            carryover = not INLINE_TIMESTAMP.search(line) and (
                len(lines) > 1 or cue.end - cue.start <= TRANSITION_MS * TICKS_PER_MS)
            if carryover:
                candidates = reversed(active) if len(lines) == 1 else active
                for index in candidates:
                    prior = output[index]
                    if index not in used and prior.text == text and prior.end >= cue.start:
                        matched = index
                        break
            if matched is None:
                matched = len(output)
                output.append(ReadableCue(cue.start, cue.end, text, [source_index]))
            else:
                output[matched].end = max(output[matched].end, cue.end)
                output[matched].source_cues.append(source_index)
            used.add(matched)
            current.append(matched)
        active = current
    return output


def create_readable_vtt(source: Path, destination: Path | None = None, check=lambda: None) -> dict:
    """Não sobrescreve arquivos. Retorna caminhos, hashes e contagens da derivação."""
    from yt_dlp.webvtt import CueBlock, Magic, ParseError, parse_fragment

    source = Path(source)
    destination = Path(destination) if destination else source.with_name(source.stem + ".readable.vtt")
    provenance_path = destination.with_suffix(".json")
    if source.resolve() in {destination.resolve(), provenance_path.resolve()}:
        raise ValueError("Escolha um destino diferente do original.")
    if destination.exists() or provenance_path.exists():
        raise ValueError("O destino ou sua proveniência já existe. Escolha outro nome; nada foi sobrescrito.")
    check()
    try:
        blocks = list(parse_fragment(source.read_bytes()))
    except (ParseError, UnicodeError) as error:
        raise ValueError("O arquivo não contém um WebVTT válido para preparar a cópia de leitura.") from error
    cues = [block for block in blocks if isinstance(block, CueBlock)]
    if not cues:
        raise ValueError("O VTT não contém cues de legenda.")
    output = normalize_cues(cues, check)
    if not output:
        raise ValueError("O VTT não contém texto de legenda.")
    stream = io.StringIO()
    header = next(block for block in blocks if isinstance(block, Magic))
    # Preservar um eventual mapa temporal; estilos e cabeçalhos ficam no original.
    Magic(extra=None, local=header.local, mpegts=header.mpegts, meta="").write_into(stream)
    for cue in output:
        text = cue.text.replace("&", "&amp;").replace("<", "&lt;")
        CueBlock(id=None, start=cue.start, end=cue.end, settings=None, text=text + "\n").write_into(stream)
    source_hash = file_digest(source, check)
    created = []
    try:
        check()
        # Criação exclusiva também protege contra colisões após a conferência acima.
        with destination.open("x", encoding="utf-8", newline="\n") as target:
            created.append(destination)
            target.write(stream.getvalue())
        output_hash = file_digest(destination, check)
        provenance = {
            "schema_version": 1, "transformation": TRANSFORMATION,
            "source": {"path": os.path.relpath(source, destination.parent), "sha256": source_hash},
            "output": {"path": destination.name, "sha256": output_hash},
            "source_cue_count": len(cues), "output_cue_count": len(output),
            "cues": [{"index": index, "start_ms": cue.start // TICKS_PER_MS,
                      "end_ms": cue.end // TICKS_PER_MS, "source_cues": cue.source_cues}
                     for index, cue in enumerate(output, 1)],
        }
        with provenance_path.open("x", encoding="utf-8") as target:
            created.append(provenance_path)
            json.dump(provenance, target, ensure_ascii=False, indent=2)
            target.write("\n")
        check()
    except BaseException:
        for path in reversed(created):
            path.unlink(missing_ok=True)
        raise
    return {"source": str(source), "output": str(destination), "provenance": str(provenance_path),
            "source_sha256": source_hash, "output_sha256": output_hash,
            "source_cue_count": len(cues), "output_cue_count": len(output)}


def main():
    parser = argparse.ArgumentParser(description="Cria um VTT legível e sua proveniência sem alterar o original.")
    parser.add_argument("source", type=Path)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    try:
        result = create_readable_vtt(args.source, args.output)
    except (ValueError, OSError) as error:
        parser.exit(1, f"Erro: {error}\n")
    print(f"VTT de leitura: {result['output']}\nProveniência: {result['provenance']}\n"
          f"Cues: {result['source_cue_count']} na fonte → {result['output_cue_count']} na cópia de leitura.")


if __name__ == "__main__":
    main()
