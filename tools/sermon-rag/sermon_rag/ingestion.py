"""Ingestão de transcrições locais (.vtt + manifest.json) das extrações do downloader."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path, PurePosixPath
from typing import Any

from .contracts import TranscriptDocument
from .vtt import parse_vtt_to_segments

_SHA256_HEX_LEN = 64


def _non_empty_text(value: Any) -> str | None:
    if isinstance(value, str):
        stripped = value.strip()
        if stripped:
            return stripped
    return None


def _ensure_no_symlink_chain(root: Path, target: Path) -> Path:
    """Garante que nenhum componente entre root e target seja symlink e que target resida em root."""
    resolved_root = root.resolve(strict=True)
    current = root
    rel_parts = target.relative_to(root).parts
    for part in rel_parts:
        current = current / part
        if current.is_symlink():
            raise ValueError(f"Link simbólico não permitido na pasta de extração: '{current.name}'.")
    resolved_target = target.resolve(strict=True)
    if not resolved_target.is_relative_to(resolved_root):
        raise ValueError("Caminho de arquivo escapa da pasta de extração autorizada.")
    return resolved_target


def _validate_relative_manifest_path(raw_rel_path: str) -> PurePosixPath:
    if not raw_rel_path or "\\" in raw_rel_path:
        raise ValueError(f"Caminho relativo inválido no manifest.json: '{raw_rel_path}'.")
    posix = PurePosixPath(raw_rel_path)
    if posix.is_absolute() or any(part in ("", ".", "..") for part in posix.parts):
        raise ValueError(f"Caminho inseguro no manifest.json: '{raw_rel_path}'.")
    return posix


def _has_usable_transcript_entry(manifest_data: Any) -> bool:
    if not isinstance(manifest_data, dict):
        return False
    files = manifest_data.get("files")
    if not isinstance(files, list):
        return False
    return any(_is_source_vtt_entry(item) for item in files)


def _is_source_vtt_entry(entry: Any) -> bool:
    if not isinstance(entry, dict):
        return False
    if entry.get("kind") != "transcript":
        return False
    if entry.get("representation", "source") != "source":
        return False
    rel_path = entry.get("path")
    if not isinstance(rel_path, str):
        return False
    lower_path = rel_path.lower()
    return lower_path.endswith(".vtt") and not lower_path.endswith(".readable.vtt")


def _track_priority_key(
    entry: dict[str, Any],
    original_index: int,
    source_language: str | None,
) -> tuple[int, int, int]:
    track_kind = entry.get("track_kind")
    kind_rank = 0 if track_kind == "published" else (1 if track_kind == "automatic" else 2)

    lang = (_non_empty_text(entry.get("language")) or "").lower()
    src_lang = (source_language or "").lower()
    if lang == "pt-br":
        lang_rank = 0
    elif lang == "pt-orig":
        lang_rank = 1
    elif lang == "pt":
        lang_rank = 2
    elif src_lang and lang == src_lang:
        lang_rank = 3
    else:
        lang_rank = 4

    return (kind_rank, lang_rank, original_index)


def resolve_extraction_revision_dir(folder_path: Path) -> Path:
    """Resolve a pasta da revisão contendo manifest.json (direta ou mais recente em youtube-<id>/extractions/)."""
    candidate = Path(folder_path)
    if candidate.is_symlink():
        raise ValueError("A pasta de extração informada não pode ser um link simbólico.")
    if not candidate.exists() or not candidate.is_dir():
        raise ValueError(f"Pasta de extração inexistente ou inválida: '{candidate}'.")

    direct_manifest = candidate / "manifest.json"
    if direct_manifest.exists():
        if direct_manifest.is_symlink() or not direct_manifest.is_file():
            raise ValueError("manifest.json inválido ou link simbólico não permitido.")
        return candidate

    extractions_dir = candidate / "extractions"
    if extractions_dir.exists() and not extractions_dir.is_symlink() and extractions_dir.is_dir():
        revisions: list[tuple[str, Path, dict[str, Any]]] = []
        for child in sorted(extractions_dir.iterdir(), key=lambda p: p.name, reverse=True):
            if child.is_symlink() or not child.is_dir():
                continue
            m_path = child / "manifest.json"
            if m_path.is_symlink() or not m_path.is_file():
                continue
            try:
                data = json.loads(m_path.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError):
                continue
            created_key = str(data.get("created_at") or child.name)
            revisions.append((created_key, child, data))

        if revisions:
            revisions.sort(key=lambda item: (item[0], item[1].name), reverse=True)
            for _, rev_dir, data in revisions:
                if _has_usable_transcript_entry(data):
                    return rev_dir
            return revisions[0][1]

    raise ValueError(
        "manifest.json não encontrado: informe a pasta da revisão (<run_id>) ou do material (youtube-<id>)."
    )


def extract_manifest_metadata(manifest: dict[str, Any]) -> tuple[str, str, str, str | None]:
    """Extrai deterministicamente video_id, video_title, preacher_name e idioma da fonte."""
    if manifest.get("schema_version") != 1:
        raise ValueError(
            f"Versão de schema do manifest.json não suportada: '{manifest.get('schema_version')}'."
        )
    source = manifest.get("source")
    if not isinstance(source, dict):
        raise ValueError("Campo 'source' ausente ou inválido no manifest.json.")

    video_id = _non_empty_text(source.get("id"))
    if not video_id:
        raise ValueError("Campo 'source.id' (video_id) ausente no manifest.json.")

    video_title = _non_empty_text(source.get("title"))
    if not video_title:
        raise ValueError("Campo 'source.title' (video_title) ausente no manifest.json.")

    preacher_name = _non_empty_text(source.get("channel")) or _non_empty_text(
        source.get("uploader")
    )
    if not preacher_name:
        raise ValueError(
            "O manifest.json não informa canal ('source.channel') nem publicador ('source.uploader')."
        )

    source_language = _non_empty_text(source.get("language"))
    return video_id, video_title, preacher_name, source_language


class LocalExtractionTranscriptSource:
    """Implementação concreta de TranscriptSource para pastas locais geradas pelo downloader."""

    def load_from_extraction_folder(self, folder_path: Path) -> TranscriptDocument:
        revision_dir = resolve_extraction_revision_dir(Path(folder_path))
        resolved_root = revision_dir.resolve(strict=True)
        manifest_path = _ensure_no_symlink_chain(revision_dir, revision_dir / "manifest.json")

        try:
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        except (OSError, UnicodeDecodeError, json.JSONDecodeError) as error:
            raise ValueError("Não foi possível ler um JSON válido em manifest.json.") from error

        if not isinstance(manifest, dict):
            raise ValueError("Estrutura raiz de manifest.json deve ser um objeto JSON.")

        video_id, video_title, preacher_name, source_language = extract_manifest_metadata(manifest)

        raw_files = manifest.get("files")
        if not isinstance(raw_files, list):
            raise ValueError("Campo 'files' ausente ou inválido no manifest.json.")

        candidates: list[tuple[int, dict[str, Any]]] = [
            (idx, entry)
            for idx, entry in enumerate(raw_files)
            if _is_source_vtt_entry(entry)
        ]
        if not candidates:
            raise ValueError(
                "Nenhuma transcrição WebVTT de origem ('kind=transcript', 'representation=source') registrada no manifest.json."
            )

        candidates.sort(
            key=lambda pair: _track_priority_key(pair[1], pair[0], source_language)
        )
        chosen_entry = candidates[0][1]

        rel_posix = _validate_relative_manifest_path(chosen_entry["path"])
        candidate_vtt = revision_dir.joinpath(*rel_posix.parts)
        if not candidate_vtt.exists() or not candidate_vtt.is_file():
            raise ValueError(
                f"Arquivo VTT registrado no manifest.json não existe em disco: '{chosen_entry['path']}'."
            )
        resolved_vtt = _ensure_no_symlink_chain(revision_dir, candidate_vtt)
        if not resolved_vtt.is_relative_to(resolved_root):
            raise ValueError("Arquivo VTT resolvido está fora da revisão autorizada.")

        vtt_bytes = resolved_vtt.read_bytes()
        if not vtt_bytes:
            raise ValueError("O arquivo VTT selecionado está vazio.")

        source_hash = hashlib.sha256(vtt_bytes).hexdigest()
        expected_sha = _non_empty_text(chosen_entry.get("sha256"))
        if expected_sha is not None:
            normalized_expected = expected_sha.lower()
            if len(normalized_expected) != _SHA256_HEX_LEN or source_hash != normalized_expected:
                raise ValueError(
                    "Integridade violada: SHA-256 calculado do arquivo VTT diverge do registrado no manifest.json."
                )

        track_language = _non_empty_text(chosen_entry.get("language")) or source_language
        segments, detected_lang = parse_vtt_to_segments(
            vtt_bytes,
            video_id=video_id,
            language=track_language,
        )
        final_language = track_language or detected_lang or "und"
        if any(seg.language != final_language for seg in segments):
            from dataclasses import replace

            segments = tuple(replace(seg, language=final_language) for seg in segments)

        return TranscriptDocument(
            video_id=video_id,
            video_title=video_title,
            preacher_name=preacher_name,
            language=final_language,
            source_hash=source_hash,
            manifest_path=str(manifest_path),
            vtt_path=str(resolved_vtt),
            segments=segments,
        )
