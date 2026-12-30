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
from PIL import Image

from material_extraction.domain import Options, format_size, parse_links, video_source
from material_extraction.process import (Cancelled, ExtractionError, ProcessRunner, RateLimited,
                                         is_forbidden_media_error, is_rate_limit_error)
from material_extraction.service import MaterialService, estimate
from material_extraction.worker import execute as worker_execute, tracks_from


VIDEO = "BaW_jenozKc"
VTT = "WEBVTT\n\n00:00:00.000 --> 00:00:01.000\nFixture autoral de teste.\n"


def plan():
    return {"info": {"id": VIDEO, "title": "Teste sintético", "duration": 1},
            "options": asdict(Options()), "media": {"audio": {"format_id": "a", "size": 1024,
                "approximate": False}},
            "tracks": [{"kind": kind, "language": "pt-BR", "generation": kind, "variants": []}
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
            (destination / f"content.{request['track']['language']}.vtt").write_text(VTT)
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

    def test_published_and_automatic_same_language_keep_provenance(self):
        info = {"subtitles": {"pt-BR": [{"ext": "vtt", "url": "https://example.test/?lang=pt-BR"}]},
                "automatic_captions": {"pt-BR": [{"ext": "vtt", "url": "https://example.test/?lang=pt&kind=asr"}],
                    "en": [{"ext": "vtt", "url": "https://example.test/?lang=pt&tlang=en"}]}}
        tracks = tracks_from(info)
        self.assertEqual(len(tracks), 2)
        self.assertEqual([t["generation"] for t in tracks], ["published", "automatic_transcription"])
        self.assertEqual(tracks[1]["source_language"], "pt")
        translated = tracks_from({"automatic_captions": {"pt-BR": [
            {"ext": "vtt", "url": "https://example.test/?lang=en&tlang=pt-BR"}]}})
        self.assertEqual(translated[0]["generation"], "automatic_translation")
        self.assertEqual(translated[0]["source_language"], "en")

    def test_subtitles_only_include_explicit_brazilian_portuguese(self):
        languages = ("ab", "aa", "de", "pt", "pt-BR", "pt-PT", "es", "es-419",
                     "en", "en-US", "en-orig", "pt-br-extra", "ptolemy", "live_chat")
        variants = {language: [{"ext": "vtt", "url": "https://example.test/vtt"}]
                    for language in languages}
        tracks = tracks_from({"subtitles": variants, "automatic_captions": variants})
        self.assertEqual([(t["kind"], t["language"]) for t in tracks],
                         [("published", "pt-BR"), ("automatic", "pt-BR")])
        self.assertEqual(len(tracks_from({"subtitles": {"PT_br": variants["pt-BR"]}})), 1)
        self.assertEqual(tracks_from({"automatic_captions": {"pt": variants["pt-BR"]}}), [])

    def test_brazilian_video_uses_original_portuguese_alias_once(self):
        variants = [{"ext": "vtt", "url": "https://example.test/?lang=pt&kind=asr"}]
        info = {"language": "pt-BR", "automatic_captions": {
            "pt": variants, "pt-PT": variants, "en": variants, "pt-orig": variants}}
        tracks = tracks_from(info)
        self.assertEqual([t["language"] for t in tracks], ["pt-orig"])
        self.assertEqual(tracks[0]["source_language"], "pt")
        self.assertEqual(tracks[0]["generation"], "automatic_transcription")
        self.assertEqual(tracks[0]["language_selection"], {"requested_language": "pt-BR",
            "basis": "video_language", "reported_video_language": "pt-BR"})

    def test_original_portuguese_fallback_requires_brazilian_video_metadata(self):
        variants = [{"ext": "vtt", "url": "https://example.test/?lang=pt&kind=asr"}]
        for language in (None, "pt", "pt-PT", "en"):
            self.assertEqual(tracks_from({"language": language, "automatic_captions": {
                "pt": variants, "pt-orig": variants}}), [])
        tracks = tracks_from({"language": "pt-BR", "automatic_captions": {"pt": variants}})
        self.assertEqual([t["language"] for t in tracks], ["pt"])

    def test_generic_translated_portuguese_is_not_treated_as_original_brazilian(self):
        variants = [{"ext": "vtt", "url": "https://example.test/?lang=en&tlang=pt"}]
        self.assertEqual(tracks_from({"language": "pt-BR", "automatic_captions": {"pt": variants}}), [])

    def test_explicit_brazilian_track_takes_priority_over_original_aliases(self):
        variants = [{"ext": "vtt", "url": "https://example.test/?lang=pt&kind=asr"}]
        tracks = tracks_from({"language": "pt-BR", "subtitles": {"pt": variants},
            "automatic_captions": {"pt-orig": variants, "pt": variants, "pt-BR": variants}})
        self.assertEqual([(t["kind"], t["language"]) for t in tracks],
                         [("published", "pt"), ("automatic", "pt-BR")])


class StorageBehaviorTests(unittest.TestCase):
    def test_download_filters_cached_plan_before_requests_and_manifest(self):
        with tempfile.TemporaryDirectory() as directory:
            item = plan()
            item["tracks"].extend({"kind": "automatic", "language": lang, "variants": []}
                                  for lang in ("ab", "pt", "pt-PT", "es", "en"))
            runner = FixtureRunner()
            result = MaterialService(runner, lambda *_: None).download([item], Path(directory))
            self.assertEqual(result["complete"], 1)
            self.assertEqual([r["track"]["language"] for r in runner.requests if "track" in r], ["pt-BR", "pt-BR"])
            manifest = json.loads(next(Path(directory).rglob("manifest.json")).read_text())
            self.assertEqual(manifest["transcripts_requested"], 2)
            self.assertEqual(manifest["transcript_language_policy"], ["pt-BR"])

    def test_download_keeps_original_vtt_and_language_provenance(self):
        with tempfile.TemporaryDirectory() as directory:
            item = plan()
            item["info"]["language"] = "pt-BR"
            item["tracks"] = [{"kind": "automatic", "language": lang,
                               "generation": "automatic_transcription", "variants": []}
                              for lang in ("pt", "pt-orig", "pt-PT", "en")]
            runner = FixtureRunner()
            result = MaterialService(runner, lambda *_: None).download([item], Path(directory))
            self.assertEqual(result["complete"], 1)
            self.assertEqual([r["track"]["language"] for r in runner.requests if "track" in r], ["pt-orig"])
            manifest_path = next(Path(directory).rglob("manifest.json"))
            manifest = json.loads(manifest_path.read_text())
            self.assertEqual(manifest["transcripts_requested"], 1)
            source, = [f for f in manifest["files"] if f["kind"] == "transcript"]
            self.assertEqual(source["language"], "pt-orig")
            self.assertEqual(source["language_selection"]["basis"], "video_language")
            self.assertEqual(source["track_id"], f"youtube:{VIDEO}:automatic:pt-orig")
            self.assertEqual((manifest_path.parent / source["path"]).read_text(), VTT)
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
            self.assertEqual(len(manifest["files"]), 3)
            self.assertEqual({f.get("kind") for f in manifest["files"]}, {"audio", "transcript"})
            self.assertTrue(all(len(f["sha256"]) == 64 for f in manifest["files"]))
            self.assertEqual({f.get("track_id") for f in manifest["files"] if f["kind"] == "transcript"},
                             {f"youtube:{VIDEO}:published:pt-BR", f"youtube:{VIDEO}:automatic:pt-BR"})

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
            self.assertIn("Transcrição em português do Brasil indisponível", estimate([item]))
            events = []
            self.assertEqual(MaterialService(FixtureRunner(), lambda *e: events.append(e)).download(
                [item], Path(directory))["partial"], 1)
            self.assertTrue(any("transcrição compatível" in value for event, value in events if event == "log"))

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

    def test_service_reuses_refreshed_info_and_updates_manifest_selection(self):
        with tempfile.TemporaryDirectory() as directory:
            item = plan()
            item["options"] = asdict(Options(audio="MP3 256 kbps", video="Até 720p", subtitles=False))
            item["info"] = {"id": VIDEO, "title": "Vídeo com URL expirada", "duration": 10,
                            "extractor_key": "Youtube", "thumbnail": "https://example.test/thumb.jpg",
                            "token": "stale"}
            item["media"] = {
                "audio": {"format_id": "251-1", "size": 1024, "approximate": False},
                "video": {"format_id": "398+251-1", "size": 4096, "approximate": False},
            }
            refreshed_selection = {"format_id": "251", "size": 2048, "approximate": False,
                                   "ext": "webm", "height": None, "acodec": "opus", "vcodec": "none"}
            refreshed_info = {**item["info"], "token": "fresh"}

            class RefreshingRunner(FixtureRunner):
                def request(self, request):
                    self.requests.append(request)
                    destination = Path(request["destination"])
                    if request["kind"] == "audio":
                        (destination / "content.mp3").write_bytes(b"refreshed-audio")
                        return {"ok": True, "info": refreshed_info, "selection": refreshed_selection}
                    if request["kind"] == "video":
                        (destination / "content.mkv").write_bytes(b"refreshed-video")
                        return {"ok": True}
                    if request["kind"] == "thumbnail":
                        (destination / "content.jpg").write_bytes(b"thumb")
                        return {"ok": True}
                    return super().request(request)

            runner = RefreshingRunner()
            result = MaterialService(runner, lambda *_: None).download([item], Path(directory))
            self.assertEqual(result["complete"], 1)
            self.assertEqual(runner.requests[0]["info"]["token"], "stale")
            self.assertEqual(runner.requests[0]["video"], "Até 720p")
            self.assertEqual(runner.requests[1]["info"]["token"], "fresh")
            manifest = json.loads(next(Path(directory).rglob("manifest.json")).read_text())
            self.assertEqual(manifest["status"], "complete")
            self.assertEqual(manifest["media_selection"]["audio"]["format_id"], "251")
            audio_file = next(f for f in manifest["files"] if f["kind"] == "audio")
            self.assertEqual(audio_file["selection"]["format_id"], "251")


class ForbiddenRecoveryWorkerTests(unittest.TestCase):
    def test_error_classification_keeps_403_and_429_distinct(self):
        self.assertTrue(is_forbidden_media_error(Exception("ERROR: unable to download video data: HTTP Error 403: Forbidden")))
        self.assertFalse(is_forbidden_media_error(Exception("HTTP Error 429: Too Many Requests")))
        self.assertTrue(is_rate_limit_error(Exception("HTTP Error 429: Too Many Requests")))

    def test_worker_refreshes_youtube_media_once_on_403_and_cleans_partials(self):
        extract_calls = []
        download_tokens = []

        class FakeYoutubeDL:
            def __init__(self, options):
                self.options = options

            def __enter__(self):
                return self

            def __exit__(self, *args):
                return False

            def sanitize_info(self, info):
                return copy.deepcopy(info)

            def extract_info(self, url, download=False):
                extract_calls.append((url, download, self.options.get("format")))
                return {"id": VIDEO, "_type": "video", "extractor_key": "Youtube", "token": "fresh",
                        "format_id": "251", "filesize": 2048, "ext": "webm", "acodec": "opus", "vcodec": "none",
                        "formats": [{"format_id": "251", "filesize": 2048, "ext": "webm",
                                     "acodec": "opus", "vcodec": "none"}]}

            def process_ie_result(self, info, download=True):
                if not download:
                    return {**info, "format_id": info.get("format_id", "251-1")}
                destination = Path(self.options["outtmpl"]).parent
                download_tokens.append(info.get("token"))
                if info.get("token") == "stale":
                    (destination / "content.webm.part").write_bytes(b"stale-partial")
                    raise RuntimeError("ERROR: unable to download video data: HTTP Error 403: Forbidden")
                if list(destination.glob("*.part")):
                    raise AssertionError("Arquivo .part anterior não foi limpo antes da renovação")
                (destination / "content.webm").write_bytes(b"fresh-media")
                return info

        with tempfile.TemporaryDirectory() as destination:
            request = {"action": "fetch", "kind": "audio", "format_id": "251-1",
                       "audio": "Original (sem reconverter)", "video": "Até 720p",
                       "destination": destination,
                       "info": {"id": VIDEO, "extractor_key": "Youtube", "token": "stale",
                                "format_id": "251-1",
                                "formats": [{"format_id": "251-1", "filesize": 1024, "ext": "webm"}]}}
            with patch("yt_dlp.YoutubeDL", FakeYoutubeDL), patch("material_extraction.worker.emit"):
                response = worker_execute(request)
            self.assertEqual(len(extract_calls), 1)
            self.assertEqual(extract_calls[0], (f"https://www.youtube.com/watch?v={VIDEO}", False, "251-1/bestaudio/best"))
            self.assertEqual(download_tokens, ["stale", "fresh"])
            self.assertEqual(response["selection"]["format_id"], "251")
            self.assertEqual(response["info"]["token"], "fresh")
            self.assertEqual([p.name for p in Path(destination).iterdir()], ["content.webm"])

    def test_worker_does_not_refresh_on_429_or_non_youtube_or_persistent_403(self):
        extract_calls = []

        class AlwaysFailYoutubeDL:
            def __init__(self, options):
                self.options = options
                self.error = AlwaysFailYoutubeDL.current_error

            def __enter__(self):
                return self

            def __exit__(self, *args):
                return False

            def sanitize_info(self, info):
                return copy.deepcopy(info)

            def extract_info(self, url, download=False):
                extract_calls.append(url)
                return {"id": VIDEO, "_type": "video", "extractor_key": "Youtube",
                        "format_id": "251", "filesize": 1024, "ext": "webm"}

            def process_ie_result(self, info, download=True):
                if not download:
                    return {**info, "format_id": "251-1"}
                raise RuntimeError(self.error)

        with tempfile.TemporaryDirectory() as destination:
            base_req = {"action": "fetch", "kind": "video", "format_id": "398+251-1",
                        "audio": "MP3 192 kbps", "video": "Até 720p", "destination": destination}
            with patch("yt_dlp.YoutubeDL", AlwaysFailYoutubeDL), patch("material_extraction.worker.emit"):
                AlwaysFailYoutubeDL.current_error = "HTTP Error 429: Too Many Requests"
                with self.assertRaisesRegex(RuntimeError, "429"):
                    worker_execute({**base_req, "info": {"id": VIDEO, "extractor_key": "Youtube"}})
                self.assertEqual(extract_calls, [])

                AlwaysFailYoutubeDL.current_error = "HTTP Error 403: Forbidden"
                with self.assertRaisesRegex(RuntimeError, "403"):
                    worker_execute({**base_req, "info": {"id": VIDEO, "extractor": "generic"}})
                self.assertEqual(extract_calls, [])

                with self.assertRaisesRegex(RuntimeError, "403"):
                    worker_execute({**base_req, "info": {"id": VIDEO, "extractor_key": "Youtube"}})
                self.assertEqual(len(extract_calls), 1)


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
        Image.new("RGB", (96, 54), "#bc351f").save(cls.root / "fixture.jpg")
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
                "thumbnail": self.url + "/fixture.jpg",
                "formats": [{"format_id": "fixture", "url": self.url + "/fixture.mp4", "ext": "mp4",
                             "vcodec": "mpeg4", "acodec": "aac"}]}
        item = plan()
        item["info"] = info
        item["media"]["audio"]["format_id"] = "fixture"
        item["media"]["video"] = {"format_id": "fixture", "size": None, "approximate": True}
        item["tracks"] = [{"kind": kind, "language": "pt-BR", "generation": kind,
                          "variants": [{"ext": "vtt", "url": self.url + "/fixture.vtt"}]}
                         for kind in ("published", "automatic")]
        runner = ProcessRunner(threading.Event(), lambda *_: None)
        with tempfile.TemporaryDirectory() as destination:
            result = MaterialService(runner, lambda *_: None).download([item], Path(destination))
            self.assertEqual(result["complete"], 1)
            manifest_path = next(Path(destination).rglob("manifest.json"))
            manifest = json.loads(manifest_path.read_text())
            self.assertEqual(len(manifest["files"]), 5, manifest["issues"])
            thumbnail, = [file for file in manifest["files"] if file["kind"] == "thumbnail"]
            self.assertEqual(thumbnail["source_url"], info["thumbnail"])
            self.assertEqual((manifest_path.parent / thumbnail["path"]).read_bytes(),
                             (self.root / "fixture.jpg").read_bytes())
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
                "track": {"kind": "published", "language": "pt-BR", "variants": [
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
