"""Somente automação: troca a fonte remota por arquivos autorais sintéticos."""
from dataclasses import asdict
from pathlib import Path
import sys

# O diretório corrente é o recurso empacotado, como na execução normal.
sys.path.insert(0, str(Path.cwd()))
from material_extraction import bridge
from material_extraction.service import MaterialService
from material_extraction.worker import tracks_from


class SyntheticService(MaterialService):
    def __init__(self, runner, emit):
        class FixtureRunner:
            check = runner.check

            def request(self, request):
                self.check()
                destination = Path(request["destination"])
                if request["kind"] == "transcript":
                    (destination / f"content.{request['track']['language']}.vtt").write_text(
                        "WEBVTT\n\n00:00:00.000 --> 00:00:02.000\nFixture autoral da extração.\n")
                else:
                    (destination / "content.mp3").write_bytes(b"synthetic-audio-fixture")
                return {"ok": True}

        super().__init__(FixtureRunner(), emit)

    def playlist(self, source):
        return {"title": "Playlist sintética", "entries": [
            {"id": "BaW_jenozKc", "title": "Primeiro", "index": 1},
            {"id": "abcdefghijk", "title": "Segundo", "index": 2}]}

    def prepare(self, sources, options):
        variants = [{"ext": "vtt", "url": "https://example.test/?lang=pt&kind=asr"}]
        info = {"title": "Fixture autoral", "duration": 2, "language": "pt-BR",
                "subtitles": {"pt-BR": variants},
                "automatic_captions": {"pt": variants, "pt-orig": variants, "pt-PT": variants}}
        return [{"info": info | {"id": s.id}, "options": asdict(options),
                 "media": {"audio": {"format_id": "fixture", "size": 1024, "approximate": False}},
                 "tracks": tracks_from(info)} for s in sources], []


bridge.MaterialService = SyntheticService
bridge.main()
