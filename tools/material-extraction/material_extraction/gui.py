"""Interface Tkinter; I/O pesado ocorre fora da thread da interface."""

from pathlib import Path
import queue
import shutil
import threading
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from .config import load_destination, save_destination
from .domain import AUDIO_OPTIONS, VIDEO_OPTIONS, Options, parse_links, video_source, size_label
from .process import Cancelled, ProcessRunner, RateLimited
from .readable_vtt import create_readable_vtt
from .service import MaterialService, check_tools, estimate


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Material Extraction · YouTube")
        self.geometry("860x760")
        self.minsize(680, 600)
        self.events = queue.Queue()
        self.stop = threading.Event()
        events = self.events

        def emit(event, value):
            events.put((event, value))

        self.runner = ProcessRunner(self.stop, emit)
        self.service = MaterialService(self.runner, emit)
        self.busy = False
        self.closing = False
        self.dialog = None
        self.destination = tk.StringVar(value=load_destination())
        self.audio = tk.StringVar(value="MP3 192 kbps")
        self.video = tk.StringVar(value=VIDEO_OPTIONS[0])
        self.subtitles = tk.BooleanVar(value=True)
        self.expand_playlists = tk.BooleanVar(value=True)
        self.status = tk.StringVar(value="Cole links e consulte os materiais para preparar o download.")
        self._build()
        self.protocol("WM_DELETE_WINDOW", self._close)
        self._poll_id = None

    def destroy(self):
        if getattr(self, "_poll_id", None):
            self.after_cancel(self._poll_id)
            self._poll_id = None
        super().destroy()

    def _build(self):
        frame = ttk.Frame(self, padding=16)
        frame.pack(fill="both", expand=True)
        frame.columnconfigure(0, weight=1)
        frame.rowconfigure(12, weight=1)
        ttk.Label(frame, text="Extração de materiais do YouTube", font=("TkDefaultFont", 16, "bold")).grid(
            row=0, column=0, sticky="w", pady=(0, 12))
        ttk.Label(frame, text="Links de vídeos e playlists (um ou vários, inclusive colados em texto):").grid(
            row=1, column=0, sticky="w")
        self.links = tk.Text(frame, height=5, wrap="word", undo=True)
        self.links.grid(row=2, column=0, sticky="ew", pady=6)
        self.links.bind("<Control-Return>", lambda _event: self._begin())
        ttk.Checkbutton(frame, text="Link de vídeo com playlist: abrir seleção da playlist",
                        variable=self.expand_playlists).grid(row=3, column=0, sticky="w")
        quality = ttk.Frame(frame)
        quality.grid(row=4, column=0, sticky="ew", pady=8)
        quality.columnconfigure(1, weight=1)
        ttk.Label(quality, text="Áudio:").grid(row=0, column=0, sticky="w", padx=(0, 10))
        ttk.Combobox(quality, textvariable=self.audio, values=AUDIO_OPTIONS, state="readonly", width=28).grid(
            row=0, column=1, sticky="ew", pady=3)
        ttk.Label(quality, text="Vídeo opcional:").grid(row=1, column=0, sticky="w", padx=(0, 10))
        ttk.Combobox(quality, textvariable=self.video, values=VIDEO_OPTIONS, state="readonly").grid(
            row=1, column=1, sticky="ew", pady=3)
        ttk.Checkbutton(frame, text="Baixar VTT em português, espanhol e inglês (publicadas e automáticas)",
                        variable=self.subtitles).grid(row=5, column=0, sticky="w")
        ttk.Label(frame, text="Destino · uma pasta por vídeo, com revisões preservadas:").grid(
            row=6, column=0, sticky="w", pady=(12, 2))
        folder = ttk.Frame(frame)
        folder.grid(row=7, column=0, sticky="ew")
        folder.columnconfigure(0, weight=1)
        ttk.Entry(folder, textvariable=self.destination).grid(row=0, column=0, sticky="ew")
        ttk.Button(folder, text="Escolher pasta…", command=self._choose_folder).grid(row=0, column=1, padx=(8, 0))
        buttons = ttk.Frame(frame)
        buttons.grid(row=8, column=0, sticky="w", pady=12)
        self.start_button = ttk.Button(buttons, text="Consultar e preparar download", command=self._begin)
        self.start_button.pack(side="left")
        self.readable_button = ttk.Button(buttons, text="Preparar VTT local…", command=self._clean_existing)
        self.readable_button.pack(side="left", padx=8)
        self.cancel_button = ttk.Button(buttons, text="Cancelar", command=self._cancel, state="disabled")
        self.cancel_button.pack(side="left", padx=8)
        self.progress = ttk.Progressbar(frame, maximum=100)
        self.progress.grid(row=9, column=0, sticky="ew")
        ttk.Label(frame, textvariable=self.status, wraplength=790).grid(row=10, column=0, sticky="w", pady=6)
        ttk.Label(frame, text="A disponibilidade depende do YouTube. Nenhuma legenda é criada por IA aqui.").grid(
            row=11, column=0, sticky="w", pady=(0, 6))
        self.log = tk.Text(frame, height=8, wrap="word", state="disabled")
        self.log.grid(row=12, column=0, sticky="nsew")
        scrollbar = ttk.Scrollbar(frame, command=self.log.yview)
        scrollbar.grid(row=12, column=1, sticky="ns")
        self.log.configure(yscrollcommand=scrollbar.set)

    def _log(self, value):
        self.log.configure(state="normal")
        self.log.insert("end", str(value) + "\n")
        # Limita o log visual; o manifesto conserva os erros de cada extração.
        if int(self.log.index("end-1c").split(".")[0]) > 1200:
            self.log.delete("1.0", "200.0")
        self.log.see("end")
        self.log.configure(state="disabled")

    def _choose_folder(self):
        folder = filedialog.askdirectory(parent=self, title="Destino dos materiais",
                                         initialdir=self.destination.get() or str(Path.home()))
        if folder:
            self.destination.set(folder)

    def _set_busy(self, value):
        self.busy = value
        if value and self._poll_id is None:
            self._poll_id = self.after(100, self._drain)
        elif not value and self._poll_id is not None:
            self.after_cancel(self._poll_id)
            self._poll_id = None
        self.start_button.configure(state="disabled" if value else "normal")
        self.readable_button.configure(state="disabled" if value else "normal")
        self.cancel_button.configure(state="normal" if value else "disabled")

    def _clean_existing(self):
        if self.busy:
            return
        source_name = filedialog.askopenfilename(parent=self, title="Escolher o VTT original",
                                                filetypes=[("Legendas WebVTT", "*.vtt")])
        if not source_name:
            return
        source = Path(source_name)
        output_name = filedialog.asksaveasfilename(
            parent=self, title="Salvar uma nova cópia de leitura", initialdir=str(source.parent),
            initialfile=source.stem + ".readable.vtt", defaultextension=".vtt",
            filetypes=[("Legendas WebVTT", "*.vtt")], confirmoverwrite=False)
        if not output_name:
            return
        destination = Path(output_name)
        check = self.runner.check
        self.stop.clear()
        self._set_busy(True)
        self.status.set("Preparando VTT local; o original será preservado…")
        self._job(lambda: create_readable_vtt(source, destination, check), "readable")

    def _job(self, function, success):
        events = self.events

        def run():
            try:
                result = function()
                events.put((success, result))
            except Cancelled:
                events.put(("cancelled", None))
            except Exception as error:
                events.put(("error", str(error)))
        threading.Thread(target=run, daemon=True).start()

    def _begin(self):
        if self.busy:
            return
        try:
            options = Options(self.audio.get(), self.video.get(), self.subtitles.get())
            sources, ignored = parse_links(self.links.get("1.0", "end"), self.expand_playlists.get())
            if not sources:
                raise ValueError("Cole pelo menos um link válido de vídeo ou playlist do YouTube.")
            if not self.destination.get().strip():
                self._choose_folder()
            if not self.destination.get().strip():
                return
            check_tools(options)
        except ValueError as error:
            messagebox.showerror("Preparação", str(error), parent=self)
            return
        self.chosen_options = options
        self.chosen_root = Path(self.destination.get()).expanduser().resolve()
        try:
            save_destination(str(self.chosen_root))
        except OSError as error:
            self._log(f"Não foi possível lembrar a pasta: {error}")
        self.pending_sources = list(sources)
        self.selected_sources = []
        self.preparation_failures = []
        self.stop.clear()
        self._set_busy(True)
        for link in ignored:
            self._log(f"Link ignorado: {link}")
        self._resolve_next()

    def _resolve_next(self):
        while self.pending_sources:
            source = self.pending_sources.pop(0)
            if source.kind == "video":
                if source not in self.selected_sources:
                    self.selected_sources.append(source)
                continue
            self.status.set("Consultando playlist…")
            service = self.service
            # Falha em uma playlist não descarta os demais links do lote.
            def get_playlist(source=source):
                try:
                    return service.playlist(source)
                except Cancelled:
                    raise
                except RateLimited:
                    raise
                except Exception as error:
                    return {"error": f"{source.url}: {error}"}
            self._job(get_playlist, "playlist")
            return
        if not self.selected_sources:
            self._finish("Nenhum vídeo selecionado ou disponível.")
            return
        service = self.service
        sources = list(self.selected_sources)
        options = self.chosen_options
        self._job(lambda: service.prepare(sources, options), "prepared")

    def _new_dialog(self, title):
        window = tk.Toplevel(self)
        self.dialog = window
        window.title(title)
        window.geometry("800x560")
        window.transient(self)
        window.grab_set()
        window.protocol("WM_DELETE_WINDOW", self._cancel)
        return window

    def _dismiss(self):
        if self.dialog is not None:
            self.dialog.grab_release()
            self.dialog.destroy()
            self.dialog = None

    def _show_playlist(self, result):
        if "error" in result:
            self.preparation_failures.append(result["error"])
            self._log(result["error"])
            self._resolve_next()
            return
        entries = result["entries"]
        if not entries:
            self._log("A playlist não retornou vídeos visíveis.")
            self._resolve_next()
            return
        window = self._new_dialog("Selecionar vídeos da playlist")
        ttk.Label(window, text=result["title"], wraplength=750, padding=12).pack(fill="x")
        ttk.Label(window, text="Todos começam selecionados. Use Ctrl/clique ou Shift para ajustar.").pack(anchor="w", padx=12)
        container = ttk.Frame(window, padding=12)
        container.pack(fill="both", expand=True)
        tree = ttk.Treeview(container, columns=("index", "title"), show="headings", selectmode="extended")
        tree.heading("index", text="Nº")
        tree.heading("title", text="Vídeo")
        tree.column("index", width=50, stretch=False)
        tree.column("title", width=650)
        for index, entry in enumerate(entries):
            tree.insert("", "end", iid=str(index), values=(entry["index"], entry["title"]))
        tree.selection_set(tree.get_children())
        tree.pack(side="left", fill="both", expand=True)
        scrollbar = ttk.Scrollbar(container, command=tree.yview)
        scrollbar.pack(side="right", fill="y")
        tree.configure(yscrollcommand=scrollbar.set)
        count = tk.StringVar()
        def update_count(_event=None):
            count.set(f"{len(tree.selection())} de {len(entries)} vídeos selecionados")
        tree.bind("<<TreeviewSelect>>", update_count)
        update_count()
        ttk.Label(window, textvariable=count).pack(anchor="w", padx=12)
        buttons = ttk.Frame(window, padding=12)
        buttons.pack(fill="x")
        ttk.Button(buttons, text="Selecionar todos", command=lambda: tree.selection_set(tree.get_children())).pack(side="left")
        ttk.Button(buttons, text="Desmarcar todos", command=lambda: tree.selection_remove(tree.selection())).pack(side="left", padx=6)
        def accept():
            selected = set(tree.selection())
            for index, entry in enumerate(entries):
                source = video_source(entry["id"])
                if str(index) in selected and source not in self.selected_sources:
                    self.selected_sources.append(source)
            self._dismiss()
            self._resolve_next()
        ttk.Button(buttons, text="Continuar com seleção", command=accept).pack(side="right")

    def _show_prepared(self, result):
        plans, failures = result
        self.preparation_failures.extend(failures)
        if not plans:
            self._finish("Não foi possível preparar os vídeos. Consulte o log.")
            return
        window = self._new_dialog("Conferir obtenção e espaço")
        text = tk.Text(window, wrap="word", padx=12, pady=12)
        text.pack(fill="both", expand=True)
        summary = f"Destino: {self.chosen_root}\n\n" + estimate(plans)
        existing = self.chosen_root
        while not existing.exists():
            existing = existing.parent
        try:
            summary += f"\n\nEspaço livre no destino: {size_label(shutil.disk_usage(existing).free)}."
        except OSError:
            summary += "\nNão foi possível consultar o espaço livre."
        if self.preparation_failures:
            summary += f"\n\n{len(self.preparation_failures)} fonte(s) falharam na consulta; detalhes no log."
        text.insert("1.0", summary)
        text.configure(state="disabled")
        buttons = ttk.Frame(window, padding=12)
        buttons.pack(fill="x")
        ttk.Button(buttons, text="Cancelar", command=self._cancel).pack(side="left")
        def download():
            self._dismiss()
            service = self.service
            destination = self.chosen_root
            self._job(lambda: service.download(plans, destination), "downloaded")
        ttk.Button(buttons, text="Baixar materiais", command=download).pack(side="right")
        self.status.set("Confira as estimativas e confirme o download.")

    def _cancel(self):
        self.stop.set()
        if self.dialog is not None:
            self._dismiss()
            self._finish("Obtenção cancelada antes do download.")
        else:
            self.status.set("Cancelando a operação e seus processos…")
            self.cancel_button.configure(state="disabled")

    def _finish(self, message):
        self._dismiss()
        self._set_busy(False)
        self.status.set(message)
        self._log(message)
        if self.closing:
            self.destroy()

    def _close(self):
        if self.busy:
            self.closing = True
            self._cancel()
        else:
            self.destroy()

    def _drain(self):
        self._poll_id = None
        for _ in range(100):
            try:
                event, value = self.events.get_nowait()
            except queue.Empty:
                break
            if self.stop.is_set() and event in {"playlist", "prepared", "downloaded", "readable"}:
                self._finish("Operação cancelada. Arquivos e manifestos já gravados foram preservados.")
            elif event == "log":
                self._log(value)
            elif event == "status":
                self.status.set(value)
            elif event == "progress":
                self.progress["value"] = value
            elif event == "playlist":
                self._show_playlist(value)
            elif event == "prepared":
                self._show_prepared(value)
            elif event == "downloaded":
                summary = (f"Finalizado: {value['complete']} completo(s), {value['partial']} parcial(is), "
                           f"{value['failed']} com falha. Fontes não preparadas: {len(self.preparation_failures)}.")
                if value.get("rate_limited"):
                    summary += (f" HTTP 429: lote interrompido; {value['not_started']} vídeo(s) não iniciado(s). "
                                "Aguarde antes de tentar novamente.")
                self._finish(summary)
            elif event == "readable":
                self._finish(f"VTT de leitura salvo: {value['output']} · "
                             f"{value['output_cue_count']} cues. Original preservado.")
            elif event in {"error", "cancelled"}:
                self._finish(str(value) if event == "error" else "Operação cancelada; revisões anteriores preservadas.")
            if self.closing and not self.busy:
                return
        if self.busy and self._poll_id is None:
            self._poll_id = self.after(100, self._drain)


def main():
    App().mainloop()
