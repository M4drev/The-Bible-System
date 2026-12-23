from io import StringIO
import json
from pathlib import Path
import subprocess
import tempfile
import threading
import unittest
from unittest.mock import patch
from PIL import Image

from material_extraction.clip_design import clip_frame, credits
from material_extraction.clips import caption_windows, clip_subtitles, probe, render, report_progress
from test_readable_vtt import PROGRESSIVE


class ClipTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.vtt = self.root / "original.vtt"
        self.vtt.write_text(PROGRESSIVE, encoding="utf-8")

    def test_cut_through_rolling_lines_and_ten_ms_transition(self):
        windows = caption_windows(self.vtt)
        self.assertEqual(windows, [[0, 100, "Olá"], [100, 1000, "Olá mundo."],
                                   [1000, 1100, "Olá mundo.\nNova"], [1100, 1990, "Olá mundo.\nNova frase."],
                                   [1990, 2000, "Nova frase."], [2000, 2100, "Nova frase.\nFim"],
                                   [2100, 3000, "Nova frase.\nFim aqui."]])
        self.assertEqual(clip_subtitles(windows, 1050, 2050),
                         "WEBVTT\n\n00:00:00.000 --> 00:00:00.050\nOlá mundo.\nNova\n\n"
                         "00:00:00.050 --> 00:00:00.940\nOlá mundo.\nNova frase.\n\n"
                         "00:00:00.940 --> 00:00:00.950\nNova frase.\n\n"
                         "00:00:00.950 --> 00:00:01.000\nNova frase.\nFim\n\n")

    def test_ffmpeg_reads_quotes_and_literal_markup_as_caption_text(self):
        self.vtt.write_text(
            'WEBVTT\n\n00:00.000 --> 00:01.000\n&quot;Jesus&quot; &amp; &lt;i&gt;\n', encoding="utf-8")
        rendered_track = self.root / "captions.vtt"
        rendered_track.write_text(clip_subtitles(caption_windows(self.vtt), 0, 1000), encoding="utf-8")
        ass = subprocess.check_output(["ffmpeg", "-v", "error", "-i", str(rendered_track), "-f", "ass", "-"],
                                      text=True)
        self.assertIn(',"Jesus" & <i>', ass)

    def test_rolls_out_oldest_words_and_preserves_a_repeated_word(self):
        self.vtt.write_text(
            "WEBVTT\n\n00:00.000 --> 00:02.000\n"
            "Um dois três quatro cinco seis sete oito\n"
            "nove dez onze doze treze catorze<00:00.500><c> quinze</c>"
            "<00:01.000><c> dezesseis</c><00:01.500><c> dezesseis.</c>\n", encoding="utf-8")
        windows = caption_windows(self.vtt)
        self.assertEqual([w[0] for w in windows], [0, 500, 1000, 1500])
        self.assertEqual([len(w[2].split()) for w in windows], [14, 15, 15, 15])
        self.assertEqual(windows[-1][2], "três quatro cinco seis sete oito\n"
                         "nove dez onze doze treze catorze quinze dezesseis dezesseis.")

    def test_plain_cues_keep_all_words_when_only_block_times_are_available(self):
        text = "Uma faixa publicada pode colocar mais de quinze palavras juntas no mesmo bloco da legenda original."
        self.vtt.write_text(f"WEBVTT\n\n00:00.000 --> 00:01.000\n{text}\n", encoding="utf-8")
        self.assertEqual(caption_windows(self.vtt), [[0, 1000, text]])

    def test_repeated_phrase_after_silence_and_bad_order(self):
        self.vtt.write_text("WEBVTT\n\n00:00.000 --> 00:01.000\nSim\n\n00:02.000 --> 00:03.000\nSim\n")
        self.assertEqual(caption_windows(self.vtt), [[0, 1000, "Sim"], [2000, 3000, "Sim"]])
        with self.vtt.open("a") as f:
            f.write("\n00:01.000 --> 00:02.000\nAnterior\n")
        with self.assertRaisesRegex(ValueError, "ordem"):
            caption_windows(self.vtt)

    def test_progress_uses_output_time_and_estimates_remaining_wall_time(self):
        stats = StringIO("out_time_us=N/A\nprogress=continue\n"
                         "out_time_us=2000000\nprogress=continue\n"
                         "out_time_us=4000000\nprogress=continue\n"
                         "out_time_us=8100000\nprogress=end\n")
        observed = []
        with patch("material_extraction.clips.monotonic", side_effect=[10, 11, 12]):
            report_progress(stats, 8000000, lambda *event: observed.append(event))
        self.assertEqual(observed, [(0, None), (25, 3), (50, 2), (99, None)])

    def test_reads_title_and_local_thumbnail_without_following_external_paths(self):
        selected = self.root / "selected"
        selected.mkdir()
        Image.new("RGB", (16, 9), (200, 30, 25)).save(self.root / "outside.jpg")
        manifest = selected / "manifest.json"
        manifest.write_text(json.dumps({"source": {"title": 'Uma história: "O chamado"'},
                                        "files": [{"kind": "thumbnail", "path": "../outside.jpg"}]}))
        title, thumbnail = credits(selected)
        self.assertEqual(title, 'Uma história: "O chamado"')
        self.assertIsNone(thumbnail)
        Image.new("RGB", (16, 9), (200, 30, 25)).save(selected / "thumbnail.png")
        title, thumbnail = credits(selected)
        self.assertEqual(thumbnail.getpixel((40, 40)), (200, 30, 25))
        composed = clip_frame(selected, "Um chamado inesperado")
        self.assertEqual(composed.getpixel((110, 1040)), (200, 30, 25))
        self.assertGreater(max(composed.crop((73, 110, 647, 344)).convert("L").tobytes()), 180)

    def test_mp4_with_sidecar_audio_burned_captions_and_gap(self):
        video, audio = self.root / "original.mkv", self.root / "audio.wav"
        subprocess.run(["ffmpeg", "-loglevel", "error", "-f", "lavfi", "-i", "color=black:s=320x180:d=3",
                        "-c:v", "ffv1", str(video)], check=True)
        subprocess.run(["ffmpeg", "-loglevel", "error", "-f", "lavfi", "-i", "sine=d=3", str(audio)], check=True)
        self.vtt.write_text("WEBVTT\n\n00:00.500 --> 00:01.400\nPRIMEIRA<00:01.000><c> PALAVRA</c>\n\n"
                            "00:02.000 --> 00:03.000\nSEGUNDA\n")
        (self.root / "manifest.json").write_text(json.dumps({"source": {"title": "Gravação de teste"}}))
        Image.new("RGB", (16, 9), (200, 30, 25)).save(self.root / "thumbnail.png")
        stop = threading.Event()
        progress = []
        out = render(self.root, video, audio, self.vtt, 750, 2750, stop,
                     lambda *event: progress.append(event), anchor="O chamado")
        self.assertEqual(progress[0], (0, None))
        self.assertEqual(progress[-1], (99, None))
        info = json.loads(subprocess.check_output(["ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json", out]))
        v, a = info["streams"]
        self.assertEqual((v["width"], v["height"], v["codec_name"], a["codec_name"]), (720, 1280, "h264", "aac"))
        self.assertAlmostEqual(float(info["format"]["duration"]), 2, delta=.04)
        def frame(time):
            data = subprocess.check_output(["ffmpeg", "-loglevel", "error", "-ss", str(time), "-i", out,
                                            "-frames:v", "1", "-pix_fmt", "rgb24", "-f", "rawvideo", "-"])
            return Image.frombytes("RGB", (720, 1280), data)
        _, _, layout = probe(video)
        y = (1280 - layout["video_height"]) // 2
        x = (720 - layout["video_width"]) // 2
        def picture(image):
            return image.crop((x + 3, y + 3, 720 - x - 3, 1280 - y - 3)).convert("L").tobytes()
        before, after = frame(.1), frame(.4)
        self.assertGreater(max(picture(before)), 180)
        self.assertGreater(sum(pixel > 180 for pixel in picture(after)), sum(pixel > 180 for pixel in picture(before)))
        self.assertLess(max(picture(frame(.8))), 16)
        self.assertGreater(max(picture(frame(1.6))), 180)
        self.assertGreater(max(before.crop((73, 110, 647, 344)).convert("L").tobytes()), 180)
        self.assertGreater(before.getpixel((110, 1040))[0], 175)
        stop.set()
        with self.assertRaisesRegex(ValueError, "cancelada"):
            render(self.root, video, audio, self.vtt, 0, 3000, stop)
        self.assertEqual(list((self.root / "Cortes").iterdir()), [Path(out)])
        with self.assertRaisesRegex(ValueError, "duração"):
            render(self.root, video, audio, self.vtt, 2000, 5000, threading.Event())

    def test_export_uses_dragged_caption_position(self):
        source = self.root / 'position.mkv'
        subprocess.run(['ffmpeg', '-v', 'error', '-f', 'lavfi', '-i', 'color=black:s=320x180:d=1',
                        '-c:v', 'ffv1', str(source)], check=True)
        output = render(self.root, source, None, self.vtt, 0, 900, threading.Event(),
                        caption_position={'x': 50, 'y': 35})
        frame = subprocess.check_output(['ffmpeg', '-v', 'error', '-ss', '0.5', '-i', output,
                    '-frames:v', '1', '-pix_fmt', 'gray', '-f', 'rawvideo', '-'])
        rows = [y for y in range(470, 810) if max(frame[y * 720 + 80:y * 720 + 640]) > 200]
        self.assertTrue(rows)
        self.assertGreater(min(rows), 510)
        self.assertLess(max(rows), 600)

    def test_caption_font_scale_changes_the_text_in_the_export(self):
        source = self.root / 'font-size.mkv'
        subprocess.run(['ffmpeg', '-v', 'error', '-f', 'lavfi', '-i', 'color=black:s=320x180:d=1',
                        '-c:v', 'ffv1', str(source)], check=True)
        self.vtt.write_text('WEBVTT\n\n00:00.000 --> 00:01.000\nPraticar\n', encoding='utf-8')
        heights = {}
        for scale in (50, 100, 150):
            output = render(self.root, source, None, self.vtt, 0, 900, threading.Event(),
                            caption_position={'x': 50, 'y': 50}, caption_scale=scale)
            frame = subprocess.check_output(['ffmpeg', '-v', 'error', '-ss', '0.5', '-i', output,
                        '-frames:v', '1', '-pix_fmt', 'gray', '-f', 'rawvideo', '-'])
            rows = [y for y in range(470, 810) if max(frame[y * 720 + 80:y * 720 + 640]) > 200]
            self.assertTrue(rows)
            heights[scale] = max(rows) - min(rows) + 1
        self.assertLess(heights[50], heights[100] * .7)
        self.assertGreater(heights[150], heights[100] * 1.35)
        for invalid in (0, 49, 201, True, 100.5, '100', float('nan')):
            with self.subTest(scale=invalid), self.assertRaisesRegex(ValueError, 'tamanho da legenda'):
                render(self.root, source, None, self.vtt, 0, 900, threading.Event(), caption_scale=invalid)

    def test_james_reference_stays_close_to_the_quote(self):
        from material_extraction.clip_outro import card, validate
        image = card({'transition': 'wipe', 'phrase': 0, 'verse': 0})
        white, blue = [], []
        for y in range(850, 1100):
            for x in range(90, 630):
                red, green, value = image.getpixel((x, y))
                if red > 180 and max(red, green, value) - min(red, green, value) < 15:
                    white.append(y)
                if value > 160 and value > red + 50:
                    blue.append(y)
        self.assertGreater(min(blue) - max(white), 15)
        self.assertLess(min(blue) - max(white), 32)
        with self.assertRaisesRegex(ValueError, 'encerramento'):
            validate({'transition': 'wipe', 'phrase': 0, 'verse': 1})

    def test_outro_transitions_append_card_keep_audio_and_reject_invalid_choice(self):
        from material_extraction.clip_outro import TRANSITIONS
        video = self.root / 'outro-source.mkv'
        subprocess.run(['ffmpeg', '-v', 'error', '-f', 'lavfi', '-i', 'color=blue:s=160x90:d=1',
                        '-f', 'lavfi', '-i', 'sine=d=1', '-c:v', 'ffv1', '-c:a', 'pcm_s16le', str(video)], check=True)
        for transition in TRANSITIONS:
            selection = {'transition': transition, 'phrase': 0, 'verse': 0}
            output = render(self.root, video, None, self.vtt, 0, 700, threading.Event(), outro=selection)
            info = json.loads(subprocess.check_output(['ffprobe', '-v', 'error', '-show_streams',
                              '-show_format', '-of', 'json', output]))
            self.assertAlmostEqual(float(info['format']['duration']), 5.5, delta=.06)
            self.assertGreater(float(info['streams'][1]['duration']), 5.4)
            last = subprocess.check_output(['ffmpeg', '-v', 'error', '-ss', '4', '-i', output,
                         '-frames:v', '1', '-pix_fmt', 'rgb24', '-f', 'rawvideo', '-'])
            image = Image.frombytes('RGB', (720, 1280), last)
            self.assertGreater(max(image.crop((75, 335, 640, 720)).convert('L').tobytes()), 180)
        with self.assertRaisesRegex(ValueError, 'encerramento'):
            render(self.root, video, None, self.vtt, 0, 700, threading.Event(),
                   outro={'transition': 'dry', 'phrase': 0, 'verse': 0})
