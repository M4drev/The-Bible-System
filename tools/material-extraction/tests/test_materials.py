"""Fixtures autorais/sintéticas; nenhuma mídia de terceiros é conservada."""

import copy
from dataclasses import asdict
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import threading
import time
import unittest
from unittest.mock import patch

from material_extraction.domain import Options, format_size, parse_links, video_source
from material_extraction.process import Cancelled, ExtractionError, ProcessRunner, RateLimited
from material_extraction.service import MaterialService, estimate
from material_extraction.worker import tracks_from


VIDEO = "BaW_jenozKc"
VTT = "WEBVTT\n\n00:00:00.000 --> 00:00:01.000\nFixture autoral de teste.\n"


def plan():
    return {"info": {"id": VIDEO, "title": "Teste sintético", "duration": 1},
            "options": asdict(Options()), "media": {"audio": {"format_id": "a", "size": 1024,
                "approximate": False}},
            "tracks": [{"kind": kind, "language": "pt", "generation": kind, "variants": []}
                       for kind in ("published", "automatic")]}


class FixtureRunner:
    def __init__(self, fail=None, cancel=None, limit=None):
        self.fail = fail
        self.cancel = cancel
        self.limit = limit
        self.requests = []

    def check(self):
        pass

    def request(self, request):
        self.requests.append(request)
        destination = Path(request["destination"])
        if self.limit == request["kind"]:
            raise RateLimited("HTTP Error 429: Too Many Requests")
        if self.cancel == request["kind"]:
            raise Cancelled()
        if self.fail == request["kind"]:
            raise ExtractionError("Falha simulada")
        if request["kind"] == "transcript":
            (destination / "content.pt.vtt").write_text(VTT)
        else:
            (destination / "content.mp3").write_bytes(b"synthetic-fixture")
        return {"ok": True}


class DomainTests(unittest.TestCase):
    def test_urls_playlist_dedup_and_embedded_video(self):
        sources, ignored = parse_links(f"https://youtu.be/{VIDEO}\nhttps://www.youtube.com/watch?v={VIDEO} "
            f"https://www.youtube.com/watch?v={VIDEO}&list=PL123456789012")
        self.assertEqual([s.kind for s in sources], ["video", "playlist"])
        self.assertFalse(ignored)
        single, _ = parse_links(f"https://youtube.com/watch?v={VIDEO}&list=PL123456789012", False)
        self.assertEqual(single, [video_source(VIDEO)])

    def test_untrusted_hosts_and_paths_not_accepted(self):
        sources, _ = parse_links(f"https://evil.youtube.com/watch?v={VIDEO} "
            f"https://youtube.com:bad/watch?v={VIDEO} https://youtube.com/@channel")
        self.assertEqual(sources, [])
        with self.assertRaises(ValueError):
            video_source("../../bad")

    def test_empty_and_invalid_options(self):
        with self.assertRaises(ValueError):
            Options("Não baixar áudio", "Não baixar vídeo", False)
        with self.assertRaises(ValueError):
            Options(audio="arbitrary")

    def test_size_does_not_invent_missing_values(self):
        self.assertEqual(format_size({"requested_formats": [{"filesize": 20}, {"filesize_approx": 30}]}), (50, True))
        self.assertEqual(format_size({"duration": 2, "tbr": 8}), (2000, True))
        self.assertEqual(format_size({}), (None, True))
        self.assertIn("VTT (tamanho desconhecido)", estimate([plan()]))

    def test_published_and_automatic_same_language_and_translation(self):
        info = {"subtitles": {"pt": [{"ext": "vtt", "url": "https://example.test/?lang=pt"}]},
                "automatic_captions": {"pt": [{"ext": "vtt", "url": "https://example.test/?lang=pt&kind=asr"}],
                    "en": [{"ext": "vtt", "url": "https://example.test/?lang=pt&tlang=en"}],
                    "live_chat": [{"ext": "json"}]}}
        tracks = tracks_from(info)
        self.assertEqual(len(tracks), 3)
        self.assertEqual([t["generation"] for t in tracks], ["published", "automatic_transcription", "automatic_translation"])
        self.assertEqual(tracks[2]["source_language"], "pt")

    def test_subtitles_only_include_portuguese_spanish_english_and_variants(self):
        languages = ("ab", "aa", "de", "pt", "pt-BR", "pt-PT", "es", "es-419",
                     "en", "en-US", "en-orig", "english", "ptolemy", "live_chat")
        variants = {language: [{"ext": "vtt", "url": "https://example.test/vtt"}]
                    for language in languages}
        tracks = tracks_from({"subtitles": variants, "automatic_captions": variants})
        expected = {"pt", "pt-BR", "pt-PT", "es", "es-419", "en", "en-US", "en-orig"}
        for kind in ("published", "automatic"):
            self.assertEqual({t["language"] for t in tracks if t["kind"] == kind}, expected)
        self.assertTrue(all(t["language"].startswith("pt") for t in tracks[:6]))


class StorageBehaviorTests(unittest.TestCase):
    def test_download_filters_cached_plan_before_requests_and_manifest(self):
        with tempfile.TemporaryDirectory() as directory:
            item = plan()
            item["tracks"].append({"kind": "automatic", "language": "ab", "variants": []})
            runner = FixtureRunner()
            result = MaterialService(runner, lambda *_: None).download([item], Path(directory))
            self.assertEqual(result["complete"], 1)
            self.assertEqual([r["track"]["language"] for r in runner.requests if "track" in r], ["pt", "pt"])
            manifest = json.loads(next(Path(directory).rglob("manifest.json")).read_text())
            self.assertEqual(manifest["transcripts_requested"], 2)
            self.assertEqual(manifest["transcript_language_policy"], ["pt", "es", "en"])

    def test_429_stops_batch_and_keeps_completed_files(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            runner = FixtureRunner(limit="transcript")
            second = plan()
            second["info"]["id"] = "abcdefghijk"
            result = MaterialService(runner, lambda *_: None).download([plan(), second], root)
            self.assertEqual([r["kind"] for r in runner.requests], ["audio", "transcript"])
            self.assertTrue(result["rate_limited"])
            self.assertEqual(result["not_started"], 1)
            self.assertEqual(result["partial"], 1)
            self.assertFalse((root / "youtube-abcdefghijk").exists())
            manifest = json.loads(next(root.rglob("manifest.json")).read_text())
            self.assertEqual(manifest["status"], "partial")
            self.assertEqual([f["kind"] for f in manifest["files"]], ["audio"])
            self.assertEqual(manifest["not_attempted"], ["transcripts/automatic/0002"])
            self.assertIn("429", manifest["issues"][0])

    def test_429_during_preparation_does_not_consult_other_videos(self):
        class Runner(FixtureRunner):
            def request(self, request):
                self.requests.append(request)
                raise RateLimited("HTTP Error 429: Too Many Requests")
        runner = Runner()
        with self.assertRaises(RateLimited):
            MaterialService(runner, lambda *_: None).prepare(
                [video_source(VIDEO), video_source("abcdefghijk")], Options())
        self.assertEqual(len(runner.requests), 1)

    def test_rerun_preserves_files_and_both_transcript_kinds(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            service = MaterialService(FixtureRunner(), lambda *_: None)
            self.assertEqual(service.download([plan()], root)["complete"], 1)
            original = {str(p.relative_to(root)): p.read_bytes() for p in root.rglob("*") if p.is_file()}
            self.assertEqual(service.download([plan()], root)["complete"], 1)
            for name, content in original.items():
                self.assertEqual((root / name).read_bytes(), content)
            manifests = list(root.rglob("manifest.json"))
            self.assertEqual(len(manifests), 2)
            manifest = json.loads(manifests[0].read_text())
            self.assertEqual(len(manifest["files"]), 7)
            self.assertEqual({f.get("kind") for f in manifest["files"]}, {"audio", "transcript", "transcript_provenance"})
            self.assertTrue(all(len(f["sha256"]) == 64 for f in manifest["files"]))
            self.assertEqual({f.get("track_id") for f in manifest["files"] if f["kind"] == "transcript"},
                             {f"youtube:{VIDEO}:published:pt", f"youtube:{VIDEO}:automatic:pt"})

    def test_track_failure_keeps_audio_and_does_not_report_success(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            result = MaterialService(FixtureRunner(fail="transcript"), lambda *_: None).download([plan()], root)
            self.assertEqual(result["partial"], 1)
            manifest = json.loads(next(root.rglob("manifest.json")).read_text())
            self.assertEqual(len(manifest["files"]), 1)
            self.assertEqual(len(manifest["issues"]), 2)

    def test_cancellation_records_incomplete_revision(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            with self.assertRaises(Cancelled):
                MaterialService(FixtureRunner(cancel="transcript"), lambda *_: None).download([plan()], root)
            manifest = json.loads(next(root.rglob("manifest.json")).read_text())
            self.assertEqual(manifest["status"], "cancelled")
            self.assertEqual(len(manifest["files"]), 1)

    def test_missing_transcripts_cannot_report_complete(self):
        with tempfile.TemporaryDirectory() as directory:
            item = plan()
            item["tracks"] = []
            self.assertEqual(MaterialService(FixtureRunner(), lambda *_: None).download(
                [item], Path(directory))["partial"], 1)

    def test_prepare_continues_after_unavailable_video(self):
        class Runner(FixtureRunner):
            def request(self, request):
                if VIDEO in request["url"]:
                    raise ExtractionError("Vídeo indisponível")
                result = plan()
                result["info"]["id"] = "abcdefghijk"
                return result
        prepared, failures = MaterialService(Runner(), lambda *_: None).prepare(
            [video_source(VIDEO), video_source("abcdefghijk")], Options())
        self.assertEqual(len(prepared), 1)
        self.assertEqual(len(failures), 1)


class LocalWorkerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not shutil.which("ffmpeg"):
            raise unittest.SkipTest("FFmpeg ausente")
        cls.temp = tempfile.TemporaryDirectory()
        cls.root = Path(cls.temp.name)
        subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "color=c=blue:s=160x120:r=10",
                        "-f", "lavfi", "-i", "sine=frequency=440:sample_rate=44100", "-t", "1",
                        "-c:v", "mpeg4", "-c:a", "aac", str(cls.root / "fixture.mp4")], check=True)
        (cls.root / "fixture.vtt").write_text(VTT)
        class Handler(SimpleHTTPRequestHandler):
            def do_GET(self):
                if self.path == "/limited.vtt":
                    self.server.limited_requests += 1
                    self.send_response(429)
                    self.send_header("Content-Length", "0")
                    self.end_headers()
                else:
                    super().do_GET()

            def log_message(self, *args):
                pass
        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), partial(Handler, directory=str(cls.root)))
        cls.server.limited_requests = 0
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()
        cls.url = f"http://127.0.0.1:{cls.server.server_port}"

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.thread.join()
        cls.temp.cleanup()

    def test_real_ytdlp_ffmpeg_and_vtt_acquisition(self):
        info = {"id": VIDEO, "title": "Fixture", "extractor": "generic", "extractor_key": "Generic",
                "webpage_url": self.url + "/fixture.mp4", "duration": 1,
                "formats": [{"format_id": "fixture", "url": self.url + "/fixture.mp4", "ext": "mp4",
                             "vcodec": "mpeg4", "acodec": "aac"}]}
        item = plan()
        item["info"] = info
        item["media"]["audio"]["format_id"] = "fixture"
        item["media"]["video"] = {"format_id": "fixture", "size": None, "approximate": True}
        item["tracks"] = [{"kind": kind, "language": "pt", "generation": kind,
                          "variants": [{"ext": "vtt", "url": self.url + "/fixture.vtt"}]}
                         for kind in ("published", "automatic")]
        runner = ProcessRunner(threading.Event(), lambda *_: None)
        with tempfile.TemporaryDirectory() as destination:
            result = MaterialService(runner, lambda *_: None).download([item], Path(destination))
            self.assertEqual(result["complete"], 1)
            manifest = json.loads(next(Path(destination).rglob("manifest.json")).read_text())
            self.assertEqual(len(manifest["files"]), 8, manifest["issues"])
            audio = next(Path(destination).rglob("*.mp3"))
            probe = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "stream=codec_name",
                                    "-of", "json", str(audio)], capture_output=True, text=True, check=True)
            self.assertEqual(json.loads(probe.stdout)["streams"][0]["codec_name"], "mp3")
            # Uma segunda extração real também preserva a anterior.
            before = audio.read_bytes()
            self.assertEqual(MaterialService(runner, lambda *_: None).download([item], Path(destination))["complete"], 1)
            self.assertEqual(audio.read_bytes(), before)

    def subtitle_request(self, destination):
        return {"action": "fetch", "kind": "transcript", "destination": destination,
                "track": {"kind": "published", "language": "pt", "variants": [
                    {"ext": "vtt", "url": self.url + "/limited.vtt"}]},
                "info": {"id": VIDEO, "title": "Fixture de limite", "extractor": "generic",
                    "formats": [{"format_id": "fixture", "ext": "mp4", "vcodec": "mpeg4", "acodec": "aac",
                                 "url": self.url + "/fixture.mp4"}]}}

    def test_subtitle_http_429_is_typed_and_not_retried(self):
        before = self.server.limited_requests
        with tempfile.TemporaryDirectory() as destination:
            with self.assertRaises(RateLimited):
                ProcessRunner(threading.Event(), lambda *_: None).request(self.subtitle_request(destination))
        self.assertEqual(self.server.limited_requests - before, 1)

    def test_wait_before_subtitle_request_is_cancelable(self):
        before = self.server.limited_requests
        stop = threading.Event()
        timer = threading.Timer(0.7, stop.set)
        timer.start()
        started = time.monotonic()
        try:
            with tempfile.TemporaryDirectory() as destination:
                with self.assertRaises(Cancelled):
                    ProcessRunner(stop, lambda *_: None).request(self.subtitle_request(destination))
            self.assertLess(time.monotonic() - started, 2.5)
            self.assertEqual(self.server.limited_requests, before)
        finally:
            timer.cancel()

    def test_process_cancellation_interrupts_blocked_network(self):
        # O servidor local demora a responder, simulando uma conexão travada.
        class SlowHandler(SimpleHTTPRequestHandler):
            def do_GET(self):
                time.sleep(3)
            def log_message(self, *args):
                pass
        server = ThreadingHTTPServer(("127.0.0.1", 0), SlowHandler)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        stop = threading.Event()
        timer = threading.Timer(0.7, stop.set)
        timer.start()
        started = time.monotonic()
        try:
            with tempfile.TemporaryDirectory() as destination:
                with self.assertRaises(Cancelled):
                    ProcessRunner(stop, lambda *_: None).request({"action": "fetch", "kind": "video",
                        "format_id": "fixture", "destination": destination,
                        "info": {"id": VIDEO, "title": "Slow fixture", "extractor": "generic",
                            "formats": [{"format_id": "fixture", "ext": "mp4", "vcodec": "mpeg4", "acodec": "aac",
                                "url": f"http://127.0.0.1:{server.server_port}/slow.mp4"}]}})
            self.assertLess(time.monotonic() - started, 2.5)
        finally:
            timer.cancel()
            server.shutdown()
            server.server_close()
            thread.join()


if __name__ == "__main__":
    unittest.main()
