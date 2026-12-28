"""Contrato verificado de invocação headless sem TTY da Antigravity CLI (`agy`)."""

from __future__ import annotations

from dataclasses import dataclass
import json
from pathlib import Path
import subprocess
from typing import Any

from .contracts import SchemaName, TokenUsage, _schema_path, validate_against_schema


class AgyCliError(RuntimeError):
    """Erro explícito de invocação, timeout ou violação de schema na CLI `agy`."""


@dataclass(frozen=True)
class AgyEnvelope:
    conversation_id: str | None
    status: str
    structured_output: dict[str, Any]
    duration_seconds: float
    usage: TokenUsage | None


def build_agy_headless_command(
    prompt: str,
    schema_name: SchemaName,
    *,
    timeout_seconds: int = 90,
    agy_executable: str = "agy",
    effort: str | None = None,
) -> list[str]:
    if not isinstance(prompt, str) or not prompt.strip():
        raise ValueError("prompt do agy não pode ser vazio.")
    if timeout_seconds < 1:
        raise ValueError("timeout_seconds deve ser >= 1.")
    schema_file = _schema_path(schema_name)
    cmd = [
        agy_executable,
        "-p",
        prompt,
        "--output-format",
        "json",
        "--json-schema",
        str(schema_file),
        "--disable-slash-commands",
        "--mode",
        "plan",
        "--print-timeout",
        f"{timeout_seconds}s",
    ]
    if effort is not None:
        cmd.extend(["--effort", effort])
    return cmd


def parse_agy_json_envelope(
    stdout: str,
    returncode: int,
    stderr: str,
    schema_name: SchemaName,
) -> AgyEnvelope:
    if returncode != 0:
        detail = stderr.strip() or stdout.strip() or f"código de saída {returncode}"
        raise AgyCliError(f"agy encerrou com falha ({returncode}): {detail}")
    if not stdout.strip():
        raise AgyCliError("agy retornou stdout vazio em modo JSON.")
    try:
        payload = json.loads(stdout)
    except json.JSONDecodeError as err:
        raise AgyCliError(f"agy retornou JSON inválido: {err}") from err
    if not isinstance(payload, dict):
        raise AgyCliError("Envelope JSON do agy deve ser um objeto.")
    status = payload.get("status")
    if status != "SUCCESS":
        raise AgyCliError(f"Status inesperado no envelope do agy: {status!r}")
    structured = payload.get("structured_output")
    if not isinstance(structured, dict):
        raise AgyCliError("Campo 'structured_output' ausente ou inválido no retorno do agy.")
    try:
        validate_against_schema(structured, schema_name)
    except ValueError as err:
        raise AgyCliError(f"Saída estruturada do agy violou o schema: {err}") from err
    raw_usage = payload.get("usage")
    usage = TokenUsage.from_dict(raw_usage) if isinstance(raw_usage, dict) else None
    duration = float(payload.get("duration_seconds") or 0.0)
    conv_id = payload.get("conversation_id")
    return AgyEnvelope(
        conversation_id=conv_id if isinstance(conv_id, str) else None,
        status=status,
        structured_output=structured,
        duration_seconds=duration,
        usage=usage,
    )


def run_agy_headless(
    prompt: str,
    schema_name: SchemaName,
    *,
    timeout_seconds: int = 90,
    agy_executable: str = "agy",
    effort: str | None = None,
    cwd: Path | None = None,
) -> AgyEnvelope:
    cmd = build_agy_headless_command(
        prompt,
        schema_name,
        timeout_seconds=timeout_seconds,
        agy_executable=agy_executable,
        effort=effort,
    )
    try:
        proc = subprocess.run(
            cmd,
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            start_new_session=True,
            timeout=timeout_seconds + 15,
            cwd=str(cwd) if cwd is not None else None,
            check=False,
        )
    except subprocess.TimeoutExpired as err:
        raise AgyCliError(f"Subprocesso agy excedeu o limite de {timeout_seconds + 15}s.") from err
    except OSError as err:
        raise AgyCliError(f"Não foi possível executar '{agy_executable}': {err}") from err
    return parse_agy_json_envelope(proc.stdout, proc.returncode, proc.stderr, schema_name)
