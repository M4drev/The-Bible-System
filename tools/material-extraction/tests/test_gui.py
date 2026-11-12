"""Testes de comportamento dos controles reais Tk; exigem display gráfico."""

import tkinter as tk
from tkinter import ttk
from pathlib import Path
import gc
import tempfile
import time
import unittest
from unittest.mock import patch

from material_extraction.domain import Options
from material_extraction.gui import App


def widgets(root):
    for child in root.winfo_children():
        yield child
        yield from widgets(child)


class GuiTests(unittest.TestCase):
    def setUp(self):
        try:
            with patch("material_extraction.gui.load_destination", return_value=""):
                self.app = App()
            self.app.withdraw()
        except tk.TclError as error:
            self.skipTest(f"Display Tk indisponível: {error}")
        self.app._set_busy(True)
        self.app.pending_sources = []
        self.app.selected_sources = []
        self.app.preparation_failures = []

    def tearDown(self):
        if hasattr(self, "app"):
            self.app.destroy()
            del self.app
            # Ciclos de widgets devem ser coletados na thread que criou o Tcl,
            # antes dos testes seguintes iniciarem suas threads de HTTP/I/O.
            gc.collect()

    def test_playlist_defaults_all_and_respects_selection(self):
        self.app._show_playlist({"title": "Playlist sintética", "entries": [
            {"id": "abcdefghijk", "index": 1, "title": "Primeiro"},
            {"id": "BaW_jenozKc", "index": 2, "title": "Segundo"}]})
        tree = next(w for w in widgets(self.app.dialog) if isinstance(w, ttk.Treeview))
        self.assertEqual(len(tree.selection()), 2)
        tree.selection_remove("0")
        with patch.object(self.app, "_resolve_next") as resolve:
            next(w for w in widgets(self.app.dialog) if isinstance(w, ttk.Button)
                 and w.cget("text") == "Continuar com seleção").invoke()
            resolve.assert_called_once()
        self.assertEqual([s.id for s in self.app.selected_sources], ["BaW_jenozKc"])
        self.assertIsNone(self.app.dialog)

    def test_cancel_dialog_leaves_interface_ready(self):
        self.app._new_dialog("Teste")
        self.app._cancel()
        self.assertFalse(self.app.busy)
        self.assertTrue(self.app.stop.is_set())
        self.assertIsNone(self.app.dialog)
        self.assertEqual(str(self.app.start_button.cget("state")), "normal")

    def test_confirmation_displays_size_before_starting_download(self):
        from test_materials import plan
        self.app.chosen_root = Path("/tmp")
        self.app.chosen_options = Options()
        with patch.object(self.app, "_job") as job:
            self.app._show_prepared(([plan()], []))
            job.assert_not_called()
            text = next(w for w in widgets(self.app.dialog) if isinstance(w, tk.Text))
            self.assertIn("vídeo adicional", text.get("1.0", "end"))
            self.assertIn("revisão", text.get("1.0", "end"))
            next(w for w in widgets(self.app.dialog) if isinstance(w, ttk.Button)
                 and w.cget("text") == "Baixar materiais").invoke()
            job.assert_called_once()

    def test_background_preparation_confirmation_and_completed_batch(self):
        from test_materials import FixtureRunner, plan
        from material_extraction.service import MaterialService

        def wait_for(predicate):
            deadline = time.monotonic() + 5
            while not predicate() and time.monotonic() < deadline:
                self.app.update()
                time.sleep(0.01)
            self.assertTrue(predicate(), self.app.status.get())

        with tempfile.TemporaryDirectory() as destination:
            self.app._set_busy(False)
            self.app.destination.set(destination)
            self.app.links.insert("1.0", "https://youtu.be/BaW_jenozKc")
            self.app.service = MaterialService(FixtureRunner(), self.app.service.emit)
            with patch.object(self.app.service, "prepare", return_value=([plan()], [])), \
                    patch("material_extraction.gui.save_destination"), \
                    patch("material_extraction.gui.check_tools"):
                self.app._begin()
                wait_for(lambda: self.app.dialog is not None)
                next(w for w in widgets(self.app.dialog) if isinstance(w, ttk.Button)
                     and w.cget("text") == "Baixar materiais").invoke()
                wait_for(lambda: not self.app.busy)
            self.assertIn("1 completo(s)", self.app.status.get())
            self.assertEqual(len(list(Path(destination).rglob("*.vtt"))), 4)
            self.assertEqual(len(list(Path(destination).rglob("manifest.json"))), 1)

    def test_existing_vtt_is_prepared_locally_without_download(self):
        from test_readable_vtt import PROGRESSIVE

        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / "source.vtt"
            output = Path(directory) / "readable.vtt"
            source.write_text(PROGRESSIVE)
            original = source.read_bytes()
            self.app._set_busy(False)
            with patch("material_extraction.gui.filedialog.askopenfilename", return_value=str(source)), \
                    patch("material_extraction.gui.filedialog.asksaveasfilename", return_value=str(output)), \
                    patch.object(self.app.runner, "request", side_effect=AssertionError("Não deve baixar")):
                self.app._clean_existing()
                deadline = time.monotonic() + 5
                while self.app.busy and time.monotonic() < deadline:
                    self.app.update()
                    time.sleep(0.01)
            self.assertFalse(self.app.busy)
            self.assertTrue(output.is_file(), self.app.status.get())
            self.assertTrue(output.with_suffix(".json").is_file())
            self.assertEqual(source.read_bytes(), original)
            self.assertIn("Original preservado", self.app.status.get())


if __name__ == "__main__":
    unittest.main()
