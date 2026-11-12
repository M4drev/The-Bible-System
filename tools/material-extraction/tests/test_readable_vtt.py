"""Fixtures autorais para normalização de legendas, sem solicitações externas."""

import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from yt_dlp.webvtt import CueBlock, parse_fragment
from material_extraction.process import Cancelled
from material_extraction.readable_vtt import create_readable_vtt, plain_text

PROGRESSIVE = """WEBVTT
Kind: captions
Language: pt

00:00:00.000 --> 00:00:00.990 align:start position:0%
 
Olá<00:00:00.100><c> mundo.</c>

00:00:00.990 --> 00:00:01.000 align:start position:0%
Olá mundo.
 

00:00:01.000 --> 00:00:01.990 align:start position:0%
Olá mundo.
Nova<00:00:01.100><c> frase.</c>

00:00:01.990 --> 00:00:02.000 align:start position:0%
Nova frase.
 

00:00:02.000 --> 00:00:03.000 align:start position:0%
Nova frase.
Fim<00:00:02.100><c> aqui.</c>

"""


def cues(path):
    return [block for block in parse_fragment(path.read_bytes()) if isinstance(block, CueBlock)]


class ReadableVttTests(unittest.TestCase):
    def prepare(self, directory, content=PROGRESSIVE):
        source = Path(directory) / "source.vtt"
        source.write_text(content, encoding="utf-8")
        return source

    def test_progressive_lines_become_readable_with_source_mapping(self):
        with tempfile.TemporaryDirectory() as directory:
            source = self.prepare(directory)
            original = source.read_bytes()
            result = create_readable_vtt(source)
            output = Path(result["output"])
            clean = cues(output)
            self.assertEqual([c.text.strip() for c in clean], ["Olá mundo.", "Nova frase.", "Fim aqui."])
            self.assertEqual((clean[0].start, clean[0].end), (0, 1990 * 90))
            self.assertNotIn("<c>", output.read_text())
            self.assertNotIn("align:", output.read_text())
            self.assertEqual(source.read_bytes(), original)
            metadata = json.loads(Path(result["provenance"]).read_text())
            self.assertEqual(metadata["source"]["sha256"], hashlib.sha256(original).hexdigest())
            self.assertEqual(metadata["output"]["sha256"], hashlib.sha256(output.read_bytes()).hexdigest())
            self.assertEqual(metadata["cues"][0]["source_cues"], [1, 2, 3])
            self.assertEqual(metadata["cues"][0]["end_ms"], 1990)

    def test_plain_cues_keep_multiline_text_and_real_repetitions(self):
        content = """WEBVTT

00:00:00.000 --> 00:00:01.000
Amém.

00:00:01.000 --> 00:00:02.000
Amém.

00:00:02.000 --> 00:00:03.000
Uma linha.
Outra linha.

"""
        with tempfile.TemporaryDirectory() as directory:
            result = create_readable_vtt(self.prepare(directory, content))
            self.assertEqual([c.text.strip() for c in cues(Path(result["output"]))],
                             ["Amém.", "Amém.", "Uma linha.\nOutra linha."])

    def test_new_word_times_and_later_occurrences_are_not_deduplicated(self):
        content = """WEBVTT

00:00:00.000 --> 00:00:01.000
Amém<00:00:00.100><c> hoje.</c>

00:00:01.000 --> 00:00:02.000
Amém<00:00:01.100><c> hoje.</c>

00:00:04.000 --> 00:00:04.010
Amém hoje.

"""
        with tempfile.TemporaryDirectory() as directory:
            result = create_readable_vtt(self.prepare(directory, content))
            self.assertEqual(len(cues(Path(result["output"]))), 3)

    def test_same_text_twice_in_one_display_preserves_two_occurrences(self):
        content = """WEBVTT

00:00:00.000 --> 00:00:01.000
Amém<00:00:00.100><c> hoje.</c>

00:00:01.000 --> 00:00:02.000
Amém hoje.
Amém hoje.

00:00:02.000 --> 00:00:02.010
Amém hoje.

"""
        with tempfile.TemporaryDirectory() as directory:
            result = create_readable_vtt(self.prepare(directory, content))
            self.assertEqual(len(cues(Path(result["output"]))), 2)

    def test_entities_and_literal_markup_are_not_executed_or_lost(self):
        content = "WEBVTT\n\n00:00:00.000 --> 00:00:01.000\n>> &lt;c&gt; &amp; <i>fé</i>\n\n"
        with tempfile.TemporaryDirectory() as directory:
            result = create_readable_vtt(self.prepare(directory, content))
            text = cues(Path(result["output"]))[0].text.strip()
            self.assertEqual(plain_text(text), ">> <c> & fé")

    def test_invalid_input_and_existing_destinations_do_not_change_files(self):
        with tempfile.TemporaryDirectory() as directory:
            source = self.prepare(directory, "não é VTT")
            with self.assertRaises(ValueError):
                create_readable_vtt(source)
            self.assertEqual(len(list(Path(directory).iterdir())), 1)
            source = self.prepare(directory)
            original = source.read_bytes()
            with self.assertRaises(ValueError):
                create_readable_vtt(source, source)
            output = Path(directory) / "existing.vtt"
            output.write_text("arquivo anterior")
            with self.assertRaises(ValueError):
                create_readable_vtt(source, output)
            self.assertEqual(source.read_bytes(), original)
            self.assertEqual(output.read_text(), "arquivo anterior")

    def test_cancellation_cleans_only_the_new_output(self):
        with tempfile.TemporaryDirectory() as directory:
            source = self.prepare(directory)
            original = source.read_bytes()
            with patch("material_extraction.readable_vtt.file_digest", side_effect=["source-hash", Cancelled()]):
                with self.assertRaises(Cancelled):
                    create_readable_vtt(source)
            self.assertEqual(list(Path(directory).iterdir()), [source])
            self.assertEqual(source.read_bytes(), original)

    def test_timestamp_map_is_preserved(self):
        content = "WEBVTT\nX-TIMESTAMP-MAP=LOCAL:00:00:01.000,MPEGTS:90000\n\n00:00:01.000 --> 00:00:02.000\nTeste.\n\n"
        with tempfile.TemporaryDirectory() as directory:
            result = create_readable_vtt(self.prepare(directory, content))
            self.assertIn("X-TIMESTAMP-MAP=LOCAL:00:00:01.000,MPEGTS:90000", Path(result["output"]).read_text())


if __name__ == "__main__":
    unittest.main()
