"""Revisões isoladas, manifesto atômico e identificação verificável dos arquivos."""

from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import uuid


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def file_digest(path: Path, check=lambda: None) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        while chunk := stream.read(1024 * 1024):
            check()
            digest.update(chunk)
    return digest.hexdigest()


def write_json(path: Path, value: dict) -> None:
    temporary = path.with_suffix(".tmp")
    with temporary.open("w", encoding="utf-8") as stream:
        json.dump(value, stream, ensure_ascii=False, indent=2)
        stream.write("\n")
        stream.flush()
    temporary.replace(path)


class Extraction:
    def __init__(self, root: Path, plan: dict):
        from .domain import TRANSCRIPT_LANGUAGES, video_source

        info = plan["info"]
        source = video_source(info["id"])
        run_id = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ-") + uuid.uuid4().hex[:12]
        self.path = root / f"youtube-{source.id}" / "extractions" / run_id
        self.path.mkdir(parents=True, exist_ok=False)
        self.manifest = {
            "schema_version": 1, "material_id": f"youtube:{source.id}",
            "extraction_id": run_id, "created_at": utc_now(), "status": "running",
            "source": {"platform": "youtube", "id": source.id, "url": source.url,
                       "title": info.get("title"), "description": info.get("description"),
                       "channel_id": info.get("channel_id"), "channel": info.get("channel"),
                       "channel_url": info.get("channel_url"), "uploader": info.get("uploader"),
                       "upload_date": info.get("upload_date"), "duration_seconds": info.get("duration"),
                       "language": info.get("language"), "license_reported": info.get("license"),
                       "distribution_permission": "not_verified"},
            "tool": {"name": "material-extraction", "version": "0.1.0",
                     "yt_dlp_version": plan.get("extractor_version")},
            "options": plan["options"], "media_selection": plan["media"],
            "transcript_language_policy": list(TRANSCRIPT_LANGUAGES),
            "transcripts_requested": len(plan["tracks"]) if plan["options"]["subtitles"] else 0,
            "files": [], "issues": [],
        }
        self.save()

    def save(self) -> None:
        write_json(self.path / "manifest.json", self.manifest)

    def _record_file(self, path: Path, kind: str, metadata: dict, check) -> dict:
        digest = file_digest(path, check)
        record = {"id": f"sha256:{digest}", "sha256": digest,
                  "path": path.relative_to(self.path).as_posix(), "kind": kind,
                  "size_bytes": path.stat().st_size, **metadata}
        self.manifest["files"].append(record)
        return record

    def record_files(self, directory: Path, kind: str, metadata: dict, check) -> None:
        files = sorted(p for p in directory.iterdir() if p.is_file()
                       and not p.name.endswith((".part", ".ytdl", ".tmp")))
        if kind == "transcript":
            files = [p for p in files if p.suffix == ".vtt" and not p.name.endswith(".readable.vtt")]
        if not files:
            raise ValueError("A obtenção não produziu o arquivo esperado.")
        for path in files:
            if not path.stat().st_size:
                raise ValueError("O arquivo obtido está vazio.")
            if kind == "transcript":
                with path.open("r", encoding="utf-8-sig") as stream:
                    if not stream.read(64).lstrip().startswith("WEBVTT"):
                        raise ValueError("A faixa obtida não contém um cabeçalho WebVTT válido.")
            source = self._record_file(path, kind, {
                **metadata, **({"representation": "source"} if kind == "transcript" else {})}, check)
            self.save()
            if kind == "transcript":
                from .readable_vtt import TRANSFORMATION, create_readable_vtt

                result = create_readable_vtt(path, check=check)
                readable = self._record_file(Path(result["output"]), "transcript", {
                    **metadata, "representation": "readable", "derived_from": source["id"],
                    "transformation": TRANSFORMATION}, check)
                self._record_file(Path(result["provenance"]), "transcript_provenance", {
                    "derived_from": source["id"], "output_file_id": readable["id"],
                    "language": metadata.get("language"), "track_id": metadata.get("track_id")}, check)
        self.save()

    def finish(self, status: str) -> None:
        self.manifest.update(status=status, finished_at=utc_now())
        self.save()
