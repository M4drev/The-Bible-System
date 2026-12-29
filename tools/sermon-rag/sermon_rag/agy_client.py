"""Contrato verificado de invocação headless sem TTY e isolada da Antigravity CLI (`agy`)."""

from __future__ import annotations

from contextlib import nullcontext
from dataclasses import dataclass
import json
import os
from pathlib import Path
import signal
import subprocess
import tempfile
import threading
from typing import Any

from .contracts import SchemaName, TokenUsage, _schema_path, validate_against_schema

DEFAULT_AGY_MODEL = "gemini-helium-low"


class AgyCliError(RuntimeError):
    """Erro explícito de invocação, timeout ou violação de schema na CLI `agy`."""


class RagOperationCancelled(RuntimeError):
    """Operação RAG cancelada explicitamente pelo usuário ou encerramento da sessão."""


@dataclass(frozen=True)
class AgyEnvelope:
    conversation_id: str | None
    status: str
    structured_output: dict[str, Any]
    duration_seconds: float
    usage: TokenUsage | None
    num_turns: int = 1


def build_agy_headless_command(
    prompt: str,
    schema_name: SchemaName,
    *,
    timeout_seconds: int = 90,
    agy_executable: str = "agy",
    effort: str | None = None,
    model: str | None = DEFAULT_AGY_MODEL,
    sandbox: bool = True,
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
    if sandbox:
        cmd.append("--sandbox")
    if effort is not None:
        cmd.extend(["--effort", effort])
    if model is not None:
        cmd.extend(["--model", model])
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
    num_turns_raw = payload.get("num_turns")
    num_turns = (
        int(num_turns_raw)
        if not isinstance(num_turns_raw, bool) and isinstance(num_turns_raw, int) and num_turns_raw >= 0
        else 1
    )
    conv_id = payload.get("conversation_id")
    return AgyEnvelope(
        conversation_id=conv_id if isinstance(conv_id, str) else None,
        status=status,
        structured_output=structured,
        duration_seconds=duration,
        usage=usage,
        num_turns=num_turns,
    )


def _terminate_process_group(proc: subprocess.Popen[str]) -> None:
    if proc.poll() is not None:
        return
    try:
        os.killpg(proc.pid, signal.SIGTERM)
    except ProcessLookupError:
        return
    except OSError:
        proc.terminate()
    try:
        proc.wait(timeout=2)
    except subprocess.TimeoutExpired:
        try:
            os.killpg(proc.pid, signal.SIGKILL)
        except OSError:
            proc.kill()
        proc.wait(timeout=2)


def run_agy_headless(
    prompt: str,
    schema_name: SchemaName,
    *,
    timeout_seconds: int = 90,
    agy_executable: str = "agy",
    effort: str | None = None,
    model: str | None = DEFAULT_AGY_MODEL,
    sandbox: bool = True,
    cwd: Path | None = None,
    isolate_cwd: bool = True,
    cancel_event: threading.Event | None = None,
) -> AgyEnvelope:
    """Executa `agy` sem TTY e, por padrão, em diretório temporário vazio sem regras do workspace."""
    if cancel_event is not None and cancel_event.is_set():
        raise RagOperationCancelled("Operação cancelada antes de iniciar o subprocesso 'agy'.")
    cmd = build_agy_headless_command(
        prompt,
        schema_name,
        timeout_seconds=timeout_seconds,
        agy_executable=agy_executable,
        effort=effort,
        model=model,
        sandbox=sandbox,
    )
    cwd_ctx = (
        tempfile.TemporaryDirectory(prefix="tbs-agy-headless-")
        if (cwd is None and isolate_cwd)
        else nullcontext(str(cwd) if cwd is not None else None)
    )
    hard_timeout = timeout_seconds + 15
    with cwd_ctx as effective_cwd:
        try:
            proc = subprocess.Popen(
                cmd,
                stdin=subprocess.DEVNULL,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                start_new_session=True,
                cwd=effective_cwd,
            )
        except OSError as err:
            raise AgyCliError(f"Não foi possível executar '{agy_executable}': {err}") from err

        watcher_stop = threading.Event()
        watcher_thread: threading.Thread | None = None
        if cancel_event is not None:
            def _watch_cancel() -> None:
                while not watcher_stop.wait(0.05):
                    if cancel_event.is_set():
                        _terminate_process_group(proc)
                        return

            watcher_thread = threading.Thread(
                target=_watch_cancel,
                name="tbs-agy-cancel-watcher",
                daemon=True,
            )
            watcher_thread.start()
            if cancel_event.is_set():
                _terminate_process_group(proc)

        try:
            stdout, stderr = proc.communicate(timeout=hard_timeout)
        except subprocess.TimeoutExpired as err:
            _terminate_process_group(proc)
            if cancel_event is not None and cancel_event.is_set():
                raise RagOperationCancelled("Subprocesso 'agy' cancelado pelo usuário.") from err
            raise AgyCliError(
                f"Subprocesso agy excedeu o limite rígido de {hard_timeout}s."
            ) from err
        except BaseException:
            _terminate_process_group(proc)
            raise
        finally:
            watcher_stop.set()
            if watcher_thread is not None:
                watcher_thread.join(timeout=1.0)

        if cancel_event is not None and cancel_event.is_set():
            _terminate_process_group(proc)
            raise RagOperationCancelled("Subprocesso 'agy' cancelado pelo usuário.")

    return parse_agy_json_envelope(stdout, proc.returncode, stderr, schema_name)
