"""Sinais sintéticos autorais; não reconhece ou compara palavras."""
import importlib.util
from pathlib import Path
import sys
import unittest

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'tools/transcript-categorization'))
spec = importlib.util.spec_from_file_location('check_media_alignment', ROOT / 'tools/transcript-categorization/check_media_alignment.py')
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)


class CorrelationTests(unittest.TestCase):
    def test_reports_shift_direction_in_milliseconds(self):
        signal = np.random.default_rng(2026).normal(size=24_000)
        delayed = np.concatenate((np.zeros(80), signal[:-80]))
        result = m.correlate(signal, delayed, 100)
        self.assertEqual(result['offset_ms'], 10)
        self.assertAlmostEqual(result['correlation'], 1, places=5)
        early = np.concatenate((signal[40:], np.zeros(40)))
        self.assertEqual(m.correlate(signal, early, 100)['offset_ms'], -5)

    def test_silence_does_not_certify_alignment(self):
        result = m.correlate(np.zeros(16_000), np.zeros(16_000), 100)
        self.assertEqual(result['status'], 'silence_or_unverifiable')
        self.assertIsNone(result['offset_ms'])

    def test_different_signals_do_not_gain_high_correlation(self):
        rng = np.random.default_rng(42)
        result = m.correlate(rng.normal(size=24_000), rng.normal(size=24_000), 100)
        self.assertLess(abs(result['correlation']), .1)


if __name__ == '__main__':
    unittest.main()
