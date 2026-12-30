"""Execução isolada e cancelável; não usa shell nem executa conteúdo importado."""

import json
import os
from pathlib import Path
import queue
import re
import signal
import subprocess
import sys
import threading


class Cancelled(Exception):
    """Interrupção solicitada pelo usuário."""


class ExtractionError(Exception):
    """Falha de obtenção que pode ser apresentada ao usuário."""


class RateLimited(ExtractionError):
    """Limitação temporária: interromper o lote sem insistir em novas requisições."""


def is_rate_limit_error(error: Exception) -> bool:
    return re.search(r"\bHTTP(?:\s+Error)?\s+429\b|\bToo Many Requests\b", str(error), re.IGNORECASE) is not None


def is_forbidden_media_error(error: Exception) -> bool:
    return (not is_rate_limit_error(error)
            and re.search(r"\bHTTP(?:\s+Error)?\s+403\b|\b403:\s*Forbidden\b", str(error), re.IGNORECASE) is not None)


class ProcessRunner:
    def __init__(self, stop: threading.Event, emit):
        self.stop = stop
        self.emit = emit

    def check(self) -> None:
        if self.stop.is_set():
            raise Cancelled("Obtenção cancelada.")

    @staticmethod
    def _kill(process: subprocess.Popen) -> None:
        if os.name == "nt":
            subprocess.run(["taskkill", "/PID", str(process.pid), "/T", "/F"],
                           capture_output=True, check=False)
        else:
            try:
                os.killpg(process.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass

    def request(self, payload: dict) -> dict:
        self.check()
        kwargs = {"start_new_session": True} if os.name != "nt" else {
            "creationflags": subprocess.CREATE_NEW_PROCESS_GROUP}
        process = subprocess.Popen(
            [sys.executable, "-u", "-m", "material_extraction.worker"],
            cwd=Path(__file__).resolve().parent.parent,
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
            text=True, encoding="utf-8", **kwargs,
        )
        lines = queue.Queue()

        def read_output():
            for line in process.stdout:
                lines.put(line)
            lines.put(None)

        # Iniciar a leitura antes de escrever: metadados de playlists podem ser grandes.
        reader = threading.Thread(target=read_output, daemon=True)
        reader.start()
        result = None
        error = None
        error_code = None
        try:
            process.stdin.write(json.dumps(payload, ensure_ascii=False))
            process.stdin.close()
            while True:
                self.check()
                try:
                    line = lines.get(timeout=0.1)
                except queue.Empty:
                    continue
                if line is None:
                    break
                try:
                    event = json.loads(line)
                except json.JSONDecodeError:
                    self.emit("log", line.rstrip())
                    continue
                if event.get("event") == "result":
                    result = event["value"]
                elif event.get("event") == "error":
                    error = event["value"]
                    error_code = event.get("code")
                else:
                    self.emit(event.get("event", "log"), event.get("value", ""))
            code = process.wait()
            self.check()
            if code or result is None:
                if error_code == "rate_limited":
                    raise RateLimited("O YouTube limitou as solicitações (HTTP 429). "
                                      "Aguarde antes de tentar novamente. " + (error or ""))
                raise ExtractionError(error or f"O processo de obtenção terminou com código {code}.")
            return result
        finally:
            if process.poll() is None:
                self._kill(process)
            process.wait()
            reader.join(timeout=2)
            process.stdout.close()
            if not process.stdin.closed:
                process.stdin.close()
