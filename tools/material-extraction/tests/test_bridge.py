"""Contrato da feature nativa com fontes sintéticas, sem acessar YouTube."""

from dataclasses import asdict
from pathlib import Path
import queue
import subprocess
import sys
import tempfile
import unittest

from material_extraction.bridge import Session
from material_extraction.domain import Options
from material_extraction.process import RateLimited
from material_extraction.service import MaterialService
from test_materials import FixtureRunner, VIDEO, plan


class BridgeTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.events = queue.Queue()
        self.runner = FixtureRunner()
        self.inspected = []
        self.rate_limited = False
        owner = self

        class Service(MaterialService):
            def playlist(self, source):
                if owner.rate_limited:
                    raise RateLimited("HTTP Error 429")
                return {"title": "Playlist sintética", "entries": [
                    {"id": VIDEO, "title": "Primeiro", "index": 1},
                    {"id": "abcdefghijk", "title": "Segundo", "index": 2}]}

            def prepare(self, sources, options):
                owner.inspected.extend(s.id for s in sources)
                return [plan() | {"options": asdict(options), "info": plan()["info"] | {"id": s.id}}
                        for s in sources], []

        def factory(runner, emit):
            self.runner.check = runner.check
            return Service(self.runner, emit)

        self.session = Session(lambda event, value: self.events.put((event, value)), factory, lambda _: None)
        self.session.settings = self.root / "settings.json"

    def tearDown(self):
        self.session.close()
        self.temp.cleanup()

    def event(self, wanted):
        while True:
            event, value = self.events.get(timeout=3)
            if event == "error" and wanted != "error":
                self.fail(value)
            if event == wanted:
                return value

    def prepare(self, links=None):
        self.session.start({"action": "prepare", "links": links or f"https://youtu.be/{VIDEO}",
                            "options": asdict(Options()), "destination": str(self.root / "files")})

    def finish_thread(self):
        self.session.thread.join(timeout=3)
        self.assertFalse(self.session.thread.is_alive())

    def test_playlist_choice_deduplicates_and_cannot_add_unlisted_videos(self):
        self.prepare(f"https://youtu.be/{VIDEO}\nhttps://youtube.com/playlist?list=PL123456789012")
        playlist = self.event("playlist")
        self.assertEqual(len(playlist["entries"]), 2)
        self.session.start({"action": "select", "ids": [VIDEO, "abcdefghijk", "unlisted123"]})
        summary = self.event("prepared")
        self.finish_thread()
        self.assertEqual(self.inspected, [VIDEO, "abcdefghijk"])
        self.assertIn("Espaço livre no destino", summary)
        self.assertIn("vídeo adicional", summary)
        self.assertFalse((self.root / "files").exists(), "Consultar não baixa arquivos")
        self.session.start({"action": "download"})
        self.assertEqual(self.event("complete")["complete"], 2)
        self.finish_thread()
        self.assertEqual(len(list(self.root.rglob("manifest.json"))), 2)
        self.session.start({"action": "download"})
        self.assertIn("antes de baixar", self.event("error"))

    def test_cancel_waiting_playlist_discards_plan_and_allows_new_preparation(self):
        self.prepare("https://youtube.com/playlist?list=PL123456789012")
        self.event("playlist")
        self.session.start({"action": "cancel"})
        self.event("cancelled")
        self.finish_thread()
        self.assertEqual(self.inspected, [])
        self.prepare()
        self.event("prepared")
        self.finish_thread()
        self.session.start({"action": "cancel"})
        self.event("cancelled")
        self.session.start({"action": "download"})
        self.assertIn("antes de baixar", self.event("error"))

    def test_close_cancels_pending_playlist_without_hanging(self):
        self.prepare("https://youtube.com/playlist?list=PL123456789012")
        self.event("playlist")
        self.session.close()
        self.assertFalse(self.session.thread.is_alive())
        self.assertFalse(list(self.root.rglob("manifest.json")))

    def test_rate_limit_during_playlist_does_not_inspect_remaining_links(self):
        self.rate_limited = True
        self.prepare(f"https://youtube.com/playlist?list=PL123456789012\nhttps://youtu.be/{VIDEO}")
        self.assertIn("429", self.event("error"))
        self.assertEqual(self.inspected, [])

    def test_removed_manual_vtt_command_is_not_exposed(self):
        with self.assertRaisesRegex(ValueError, "Operação desconhecida"):
            self.session.start({"action": "readable", "source": "source.vtt", "output": "copy.vtt"})

    def test_closed_output_pipe_exits_without_traceback(self):
        process = subprocess.Popen([sys.executable, "-B", "-u", "-m", "material_extraction.bridge"],
                                   cwd=Path(__file__).resolve().parents[1], stdin=subprocess.PIPE,
                                   stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        process.stdout.close()
        process.stdin.close()
        self.assertEqual(process.wait(timeout=3), 0)
        self.assertEqual(process.stderr.read(), b"")
        process.stderr.close()

    def test_invalid_links_do_not_download_or_leave_reusable_plans(self):
        self.prepare("https://example.test/nao-e-youtube")
        self.assertIn("link válido", self.event("error"))
        self.finish_thread()
        self.assertEqual(self.session.plans, [])
        self.assertFalse(self.runner.requests)


if __name__ == "__main__":
    unittest.main()
