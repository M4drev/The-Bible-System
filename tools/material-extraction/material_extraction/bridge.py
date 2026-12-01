"""Sessão JSONL da feature Tauri; reutiliza o serviço sem abrir a interface Tk."""

import json
from pathlib import Path
import os
import queue
import shutil
import sys
import threading

from .config import load_destination, save_destination
from .domain import AUDIO_OPTIONS, VIDEO_OPTIONS, Options, parse_links, size_label, video_source
from .process import Cancelled, ProcessRunner, RateLimited
from .service import MaterialService, check_tools, estimate


class Session:
    def __init__(self, emit, service_factory=None, tools=check_tools):
        self.emit = emit
        self.stop = threading.Event()
        self.choices = queue.Queue()
        self.thread = None
        self.plans = []
        self.root = None
        self.tools = tools
        self.service = (service_factory or MaterialService)(ProcessRunner(self.stop, emit), emit)
        self.settings = Path(os.environ.get("TBS_EXTRACTION_SETTINGS", str(Path.home() / ".config/material-extraction/settings.json")))

    def start(self, request):
        action = request.get("action")
        if action == "cancel":
            self.stop.set()
            self.plans = []
            self.choices.put(None)
            if self.thread is None or not self.thread.is_alive():
                self.emit("cancelled", "Operação cancelada; arquivos finalizados preservados.")
            return
        if action == "select":
            selected = request.get("ids")
            if not isinstance(selected, list) or not all(isinstance(x, str) for x in selected):
                raise ValueError("Seleção de playlist inválida.")
            self.choices.put(selected)
            return
        if action not in {"prepare", "download"}:
            raise ValueError("Operação desconhecida.")
        if self.thread is not None and self.thread.is_alive():
            raise ValueError("Aguarde ou cancele a operação atual.")
        self.stop.clear()
        self.choices = queue.Queue()
        self.thread = threading.Thread(target=self._run, args=(action, request))
        self.thread.start()

    def _run(self, action, request):
        try:
            if action == "prepare":
                self.prepare(request)
            else:
                if not self.plans or self.root is None:
                    raise ValueError("Consulte os links e confira a estimativa antes de baixar.")
                plans, self.plans = self.plans, []
                self.emit("complete", self.service.download(plans, self.root))
        except Cancelled:
            self.plans = []
            self.emit("cancelled", "Operação cancelada; arquivos finalizados preservados.")
        except Exception as error:
            self.plans = []
            self.emit("error", str(error))

    def prepare(self, request):
        self.plans = []
        links, destination = request.get("links"), request.get("destination")
        if not isinstance(links, str) or len(links) > 100_000:
            raise ValueError("Lista de links inválida ou muito longa.")
        if not isinstance(destination, str) or not destination.strip():
            raise ValueError("Escolha a pasta de destino.")
        options = Options(**request["options"])
        sources, ignored = parse_links(links, request.get("expand_playlists", True))
        if not sources:
            raise ValueError("Cole pelo menos um link válido de vídeo ou playlist do YouTube.")
        self.tools(options)
        self.root = Path(destination).expanduser().resolve()
        for link in ignored:
            self.emit("log", "Link ignorado: " + link)
        try:
            save_destination(str(self.root), self.settings)
        except OSError as error:
            self.emit("log", f"Não foi possível lembrar a pasta: {error}")
        selected, failures = [], []
        for source in sources:
            self.service.runner.check()
            if source.kind == "video":
                if source not in selected:
                    selected.append(source)
                continue
            self.emit("status", "Consultando playlist…")
            try:
                playlist = self.service.playlist(source)
            except (Cancelled, RateLimited):
                raise
            except Exception as error:
                failures.append(f"{source.url}: {error}")
                self.emit("log", failures[-1])
                continue
            if not playlist["entries"]:
                self.emit("log", "A playlist não retornou vídeos visíveis.")
                continue
            self.emit("playlist", playlist)
            ids = None
            while ids is None:
                self.service.runner.check()
                try:
                    ids = self.choices.get(timeout=.1)
                except queue.Empty:
                    pass
            # A seleção não pode introduzir um vídeo que não veio da playlist.
            for entry in playlist["entries"]:
                video = video_source(entry["id"])
                if entry["id"] in ids and video not in selected:
                    selected.append(video)
        if not selected:
            raise ValueError("Nenhum vídeo selecionado ou disponível.")
        plans, errors = self.service.prepare(selected, options)
        failures.extend(errors)
        if not plans:
            raise ValueError("Não foi possível preparar os vídeos. Consulte o log.")
        self.service.runner.check()
        self.plans = plans
        summary = f"Destino: {self.root}\n\n" + estimate(plans)
        existing = self.root
        while not existing.exists():
            existing = existing.parent
        try:
            summary += f"\n\nEspaço livre no destino: {size_label(shutil.disk_usage(existing).free)}."
        except OSError:
            summary += "\nNão foi possível consultar o espaço livre."
        if failures:
            summary += f"\n\n{len(failures)} fonte(s) falharam na consulta; detalhes no log."
        self.emit("prepared", summary)

    def close(self):
        self.stop.set()
        self.choices.put(None)
        if self.thread is not None:
            self.thread.join()


def main():
    lock = threading.Lock()

    def emit(event, value):
        with lock:
            try:
                print(json.dumps({"event": event, "value": value}, ensure_ascii=False), flush=True)
            except BrokenPipeError:
                # A janela pode desaparecer antes do primeiro evento; ainda cancelar os filhos.
                session.stop.set()
                sys.stdout = open(os.devnull, "w", encoding="utf-8")

    session = Session(emit)
    emit("ready", {"destination": load_destination(session.settings) or load_destination(), "audio": AUDIO_OPTIONS, "video": VIDEO_OPTIONS})
    try:
        for line in sys.stdin:
            try:
                request = json.loads(line)
                if not isinstance(request, dict):
                    raise ValueError("Solicitação inválida.")
                session.start(request)
            except Exception as error:
                emit("error", str(error))
    finally:
        session.close()


if __name__ == "__main__":
    main()
