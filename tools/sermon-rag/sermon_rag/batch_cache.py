"""Cache persistente e atômico por hash de lote e telemetria de tokens/latência para o chunking via `agy`."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import tempfile
from typing import Any, Mapping, Sequence

from .contracts import (
    BibleReference,
    LlmChunkBoundary,
    TokenUsage,
    TranscriptSegment,
    _schema_path,
)

_SAFE_DIR_NAME_RE = re.compile(r"[^A-Za-z0-9._-]+")
_SHA256_HEX_RE = re.compile(r"^[0-9a-f]{64}$")


def compute_chunking_schema_sha256() -> str:
    return hashlib.sha256(_schema_path("chunking").read_bytes()).hexdigest()


def _serialize_segment_for_hash(segment: TranscriptSegment) -> dict[str, Any]:
    return {
        "segment_id": segment.segment_id,
        "start_sec": round(segment.start_sec, 3),
        "end_sec": round(segment.end_sec, 3),
        "text_clean": segment.text_clean,
    }


def compute_batch_hash(
    *,
    prompt_version: str,
    schema_sha256: str,
    video_id: str,
    video_title: str,
    preacher_name: str,
    language: str,
    target_min_tokens: int,
    target_max_tokens: int,
    context_max_tokens: int,
    require_blivre_coverage: bool,
    previous_topic: str | None,
    context_segments: Sequence[TranscriptSegment],
    target_segments: Sequence[TranscriptSegment],
) -> str:
    """Calcula o SHA-256 determinístico de todas as entradas que afetam a decisão do lote."""
    payload = {
        "prompt_version": prompt_version,
        "schema_sha256": schema_sha256,
        "video_id": video_id,
        "video_title": video_title,
        "preacher_name": preacher_name,
        "language": language,
        "target_min_tokens": target_min_tokens,
        "target_max_tokens": target_max_tokens,
        "context_max_tokens": context_max_tokens,
        "require_blivre_coverage": require_blivre_coverage,
        "previous_topic": previous_topic,
        "context_segments": [_serialize_segment_for_hash(s) for s in context_segments],
        "target_segments": [_serialize_segment_for_hash(s) for s in target_segments],
    }
    canonical = json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


@dataclass(frozen=True)
class CachedBatchEntry:
    batch_hash: str
    video_id: str
    batch_start_id: str
    batch_end_id: str
    boundaries: tuple[LlmChunkBoundary, ...]
    discarded_references: tuple[str, ...]
    usage: TokenUsage | None
    saved_at: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "batch_hash": self.batch_hash,
            "video_id": self.video_id,
            "batch_start_id": self.batch_start_id,
            "batch_end_id": self.batch_end_id,
            "boundaries": [
                {
                    "segment_start_id": b.segment_start_id,
                    "segment_end_id": b.segment_end_id,
                    "topic": b.topic,
                    "context_description": b.context_description,
                    "boundary_reason": b.boundary_reason,
                    "bible_references": [r.to_dict() for r in b.bible_references],
                }
                for b in self.boundaries
            ],
            "discarded_references": list(self.discarded_references),
            "usage": (
                {
                    "input_tokens": self.usage.input_tokens,
                    "output_tokens": self.usage.output_tokens,
                    "thinking_tokens": self.usage.thinking_tokens,
                    "cache_read_tokens": self.usage.cache_read_tokens,
                    "total_tokens": self.usage.total_tokens,
                }
                if self.usage is not None
                else None
            ),
            "saved_at": self.saved_at,
        }

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> CachedBatchEntry:
        batch_hash = data.get("batch_hash")
        if not isinstance(batch_hash, str) or not _SHA256_HEX_RE.match(batch_hash):
            raise ValueError("batch_hash inválido no cache.")
        video_id = data.get("video_id")
        batch_start_id = data.get("batch_start_id")
        batch_end_id = data.get("batch_end_id")
        saved_at = data.get("saved_at")
        if not all(isinstance(v, str) and v.strip() for v in (video_id, batch_start_id, batch_end_id, saved_at)):
            raise ValueError("Metadados obrigatórios ausentes no cache.")
        raw_boundaries = data.get("boundaries")
        if not isinstance(raw_boundaries, list) or not raw_boundaries:
            raise ValueError("Lista 'boundaries' ausente ou vazia no cache.")
        boundaries = tuple(
            LlmChunkBoundary(
                segment_start_id=item["segment_start_id"],
                segment_end_id=item["segment_end_id"],
                topic=item["topic"],
                context_description=item["context_description"],
                bible_references=tuple(
                    BibleReference.from_dict(ref) for ref in item["bible_references"]
                ),
                boundary_reason=item.get("boundary_reason"),
            )
            for item in raw_boundaries
        )
        raw_discarded = data.get("discarded_references", [])
        if not isinstance(raw_discarded, list) or not all(isinstance(x, str) for x in raw_discarded):
            raise ValueError("Campo 'discarded_references' inválido no cache.")
        raw_usage = data.get("usage")
        usage = TokenUsage.from_dict(dict(raw_usage)) if isinstance(raw_usage, Mapping) else None
        return cls(
            batch_hash=batch_hash,
            video_id=str(video_id),
            batch_start_id=str(batch_start_id),
            batch_end_id=str(batch_end_id),
            boundaries=boundaries,
            discarded_references=tuple(raw_discarded),
            usage=usage,
            saved_at=str(saved_at),
        )


def _sanitize_video_dir_name(video_id: str) -> str:
    cleaned = _SAFE_DIR_NAME_RE.sub("_", video_id.strip()).strip("._")
    digest_prefix = hashlib.sha256(video_id.encode("utf-8")).hexdigest()[:8]
    base = cleaned[:48] if cleaned else "video"
    return f"{base}-{digest_prefix}"


class ChunkingBatchCache:
    """Cache persistente por hash de lote com escrita atômica e descarte seguro de entradas corrompidas."""

    def __init__(self, cache_dir: Path | None) -> None:
        self._cache_dir = Path(cache_dir).resolve() if cache_dir is not None else None

    @property
    def cache_dir(self) -> Path | None:
        return self._cache_dir

    def _entry_path(self, video_id: str, batch_hash: str) -> Path | None:
        if self._cache_dir is None:
            return None
        if not _SHA256_HEX_RE.match(batch_hash):
            raise ValueError(f"batch_hash inválido: {batch_hash!r}")
        if self._cache_dir.exists() and self._cache_dir.is_symlink():
            raise ValueError(f"Diretório de cache não pode ser link simbólico: {self._cache_dir}")
        sub_dir = self._cache_dir / _sanitize_video_dir_name(video_id)
        target = sub_dir / f"{batch_hash}.json"
        resolved_parent = sub_dir.resolve(strict=False)
        if not resolved_parent.is_relative_to(self._cache_dir):
            raise ValueError("Caminho de cache escapou do diretório autorizado.")
        return target

    def load(self, video_id: str, batch_hash: str) -> CachedBatchEntry | None:
        path = self._entry_path(video_id, batch_hash)
        if path is None or not path.exists():
            return None
        if path.is_symlink():
            raise ValueError(f"Arquivo de cache inseguro (link simbólico): {path}")
        try:
            raw = json.loads(path.read_text(encoding="utf-8"))
            if not isinstance(raw, Mapping):
                raise ValueError("Raiz do cache não é objeto JSON.")
            entry = CachedBatchEntry.from_dict(raw)
            if entry.batch_hash != batch_hash or entry.video_id != video_id:
                raise ValueError("Divergência de identidade no arquivo de cache.")
            return entry
        except (OSError, ValueError, KeyError, TypeError):
            try:
                path.unlink(missing_ok=True)
            except OSError:
                pass
            return None

    def save(
        self,
        *,
        video_id: str,
        batch_hash: str,
        batch_start_id: str,
        batch_end_id: str,
        boundaries: Sequence[LlmChunkBoundary],
        discarded_references: Sequence[str] = (),
        usage: TokenUsage | None = None,
        saved_at: str | None = None,
    ) -> CachedBatchEntry:
        entry = CachedBatchEntry(
            batch_hash=batch_hash,
            video_id=video_id,
            batch_start_id=batch_start_id,
            batch_end_id=batch_end_id,
            boundaries=tuple(boundaries),
            discarded_references=tuple(discarded_references),
            usage=usage,
            saved_at=saved_at or datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        )
        path = self._entry_path(video_id, batch_hash)
        if path is None:
            return entry

        path.parent.mkdir(parents=True, exist_ok=True)
        if path.parent.is_symlink():
            raise ValueError(f"Subpasta de cache não pode ser link simbólico: {path.parent}")

        payload_text = json.dumps(entry.to_dict(), ensure_ascii=False, indent=2) + "\n"
        tmp_path: Path | None = None
        try:
            with tempfile.NamedTemporaryFile(
                mode="w",
                encoding="utf-8",
                dir=str(path.parent),
                prefix=".tmp-batch-",
                suffix=".json",
                delete=False,
            ) as tmp_file:
                tmp_path = Path(tmp_file.name)
                tmp_file.write(payload_text)
                tmp_file.flush()
                os.fsync(tmp_file.fileno())
            os.replace(tmp_path, path)
            tmp_path = None
        finally:
            if tmp_path is not None:
                try:
                    tmp_path.unlink(missing_ok=True)
                except OSError:
                    pass
        return entry


def add_token_usage(acc: TokenUsage, delta: TokenUsage | None) -> TokenUsage:
    if delta is None:
        return acc
    return TokenUsage(
        input_tokens=acc.input_tokens + delta.input_tokens,
        output_tokens=acc.output_tokens + delta.output_tokens,
        thinking_tokens=acc.thinking_tokens + delta.thinking_tokens,
        cache_read_tokens=acc.cache_read_tokens + delta.cache_read_tokens,
        total_tokens=acc.total_tokens + delta.total_tokens,
    )


EMPTY_TOKEN_USAGE = TokenUsage(
    input_tokens=0,
    output_tokens=0,
    thinking_tokens=0,
    cache_read_tokens=0,
    total_tokens=0,
)


@dataclass(frozen=True)
class ChunkingTelemetry:
    video_id: str
    batches_total: int
    cache_hits: int
    agy_calls: int
    retries: int
    discarded_references: tuple[str, ...]
    duration_ms: float
    usage: TokenUsage
