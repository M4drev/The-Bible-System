"""Dados sintéticos autorais; não exigem os arquivos privados do piloto."""
import copy
import importlib.util
import json
from pathlib import Path
import tempfile
import subprocess
import sys
import unittest

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location('categorization', ROOT / 'tools/transcript-categorization/validate.py')
v = importlib.util.module_from_spec(spec)
spec.loader.exec_module(v)


def analysis():
    return {
        'format': 'tbs.transcript-categorization', 'schema_version': 2,
        'source': {**{k: 'synthetic' for k in ('material_id', 'material_version_id', 'title', 'url', 'transcript_path', 'transcript_sha256', 'track_id', 'language', 'generation', 'representation', 'raw_path', 'raw_sha256', 'map_path', 'map_sha256', 'manifest_sha256')}, 'distribution_permission': 'not_verified', 'media_alignment': 'unverified'},
        'processing': {'id': 'run:1', 'method': 'codex-whole-transcript', 'model': None, 'prompt_sha256': 'synthetic', 'contract_sha256': 'synthetic', 'created_at': '2026-11-12', 'previous_revision': None, 'audio_reviewed': False},
        'coverage': {'first_cue': 1, 'last_cue': 3, 'complete': True, 'source_ending': 'uncertain', 'notes': []},
        'contexts': [{'id': 'ctx:1', 'selector': [1, 3], 'title': 'Contexto sintético', 'summary': 'Demonstra seletores.', 'categories': ['explanation'], 'resumes_context_id': None}],
        'marks': [{'id': 'mark:1', 'context_id': 'ctx:1', 'selector': [1, 1], 'kind': 'citation', 'title': 'Referência sintética'}, {'id': 'mark:2', 'context_id': 'ctx:1', 'selector': [3, 3], 'kind': 'resumption', 'title': 'Retomada'}],
        'occurrences': [{'id': 'occ:1', 'mark_id': 'mark:1', 'relation_kind': 'explicit', 'role': 'main', 'spoken_reference': 'Josué 1:9', 'target_mode': 'single', 'targets': [{'id': 'occ:1:target:1', 'scope': 'verse_range', 'book_id': 'JOS', 'start': {'chapter': 1, 'verse': '9'}, 'end': {'chapter': 1, 'verse': '9'}, 'address_origin': 'spoken', 'certainty': 'identified', 'versification_id': None, 'quoted_edition_id': None}], 'rationale': 'Endereço do exemplo.', 'review_status': 'suggested'}],
        'people': [], 'person_material_links': [], 'issues': []}


class ValidationTests(unittest.TestCase):
    def setUp(self):
        self.data = analysis()
        self.cues = [{'start_ms': 0, 'end_ms': 1000, 'text': 'Exemplo'}] * 3

    def validate(self):
        v.validate_shape(self.data, json.loads(v.SCHEMA.read_text()))
        v.validate_relations(self.data, self.cues)

    def test_valid_and_repeated_reference_remains_distinct(self):
        second = copy.deepcopy(self.data['occurrences'][0])
        second.update(id='occ:2', mark_id='mark:2')
        second['targets'][0]['id'] = 'occ:2:target:1'
        self.data['occurrences'].append(second)
        self.validate()
        self.assertEqual(len(self.data['occurrences']), 2)

    def test_alternatives_remain_candidates(self):
        occurrence = self.data['occurrences'][0]
        occurrence['target_mode'] = 'alternatives'
        second = copy.deepcopy(occurrence['targets'][0])
        second['id'] = 'target:2'
        occurrence['targets'].append(second)
        with self.assertRaisesRegex(ValueError, 'Alternativa'):
            self.validate()
        for t in occurrence['targets']:
            t['certainty'] = 'candidate'
        self.validate()

    def test_testimony_needs_no_biblical_target(self):
        self.data['marks'].append({'id': 'story:1', 'context_id': 'ctx:1', 'selector': [2, 2], 'kind': 'testimony', 'title': 'Relato sintético'})
        self.validate()

    def test_rejects_lost_coverage(self):
        self.data['contexts'][0]['selector'] = [2, 3]
        with self.assertRaisesRegex(ValueError, 'sem contexto'):
            self.validate()

    def test_rejects_missing_mark(self):
        self.data['occurrences'][0]['mark_id'] = 'absent'
        with self.assertRaisesRegex(ValueError, 'Marcação'):
            self.validate()

    def test_rejects_duplicate_id(self):
        self.data['marks'][1]['id'] = 'mark:1'
        with self.assertRaisesRegex(ValueError, 'duplicado'):
            self.validate()

    def test_rejects_invalid_selector_and_outside_parent(self):
        for value in ([0, 1], [3, 2], [1, 4]):
            self.data['marks'][0]['selector'] = value
            with self.assertRaises(ValueError):
                self.validate()
        self.data['marks'][0]['selector'] = [1, 1]
        self.data['contexts'][0]['selector'] = [1, 2]
        self.data['contexts'].append({**self.data['contexts'][0], 'id': 'ctx:2', 'selector': [3, 3]})
        with self.assertRaisesRegex(ValueError, 'fora do contexto'):
            self.validate()

    def test_rejects_cycles(self):
        self.data['contexts'][0]['resumes_context_id'] = 'ctx:1'
        with self.assertRaisesRegex(ValueError, 'cíclica'):
            self.validate()

    def test_rejects_fabricated_feedback_and_copied_speech(self):
        for key in ('feedback', 'text'):
            self.data['occurrences'][0][key] = 'unwanted'
            with self.assertRaisesRegex(ValueError, 'desconhecidos'):
                self.validate()
            del self.data['occurrences'][0][key]

    def test_rejects_partial_analysis_and_personal_approval(self):
        self.data['coverage']['complete'] = False
        with self.assertRaises(ValueError):
            self.validate()
        self.data['coverage']['complete'] = True
        self.data['occurrences'][0]['review_status'] = 'approved'
        with self.assertRaises(ValueError):
            self.validate()

    def test_rejects_topic_classification_and_old_format(self):
        for key in ('themes', 'theme_links'):
            self.data[key] = []
            with self.assertRaisesRegex(ValueError, 'desconhecidos'):
                self.validate()
            del self.data[key]
        self.data['schema_version'] = 1
        with self.assertRaises(ValueError):
            self.validate()

    def test_rejects_invalid_shape(self):
        self.data['schema_version'] = True
        with self.assertRaises(ValueError):
            self.validate()

    def test_corpus_does_not_assert_equivalence(self):
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory)
            (base / 'manifest.json').write_text(json.dumps({'snapshot_id': 'synthetic', 'versification_id': 'fixture:v1'}))
            records = [{'type': 'book', 'code': 'JOS'}, {'type': 'chapter', 'book_code': 'JOS', 'number': 1}, {'type': 'verse', 'book_code': 'JOS', 'chapter': 1, 'label': '9'}]
            (base / 'records.jsonl').write_text('\n'.join(json.dumps(r) for r in records))
            result = v.check_corpus(self.data, base)
            self.assertEqual(result['unmapped_targets'], ['occ:1:target:1'])
            self.data['occurrences'][0]['targets'][0]['start']['verse'] = '999'
            with self.assertRaisesRegex(ValueError, 'Versículo ausente'):
                v.check_corpus(self.data, base)

    def test_vtt_keeps_overlapping_cues_and_raw_settings(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'source.vtt'
            path.write_text('WEBVTT\n\n00:00:00.000 --> 00:00:02.000 align:start position:0%\nExemplo autoral.\n\n00:00:01.000 --> 00:00:03.000\nOutro exemplo.\n')
            cues = v.read_cues(path)
            self.assertEqual([(c['start_ms'], c['end_ms']) for c in cues], [(0, 2000), (1000, 3000)])

    def test_raw_cue_whitespace_does_not_split_the_source(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'raw.vtt'
            path.write_text('WEBVTT\n\n00:00:00.000 --> 00:00:01.000 align:start\n \nExemplo autoral.\n\n00:00:01.000 --> 00:00:01.010\n \n')
            cues = v.read_cues(path)
            self.assertEqual(len(cues), 2)
            self.assertIn('Exemplo autoral.', cues[0]['text'])

    def test_prepare_checks_lineage_and_preserves_previous_output(self):
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory)
            vtt = 'WEBVTT\n\n00:00:00.000 --> 00:00:01.000\nTexto sintético autoral.\n'
            (base / 'raw.vtt').write_text(vtt)
            (base / 'readable.vtt').write_text(vtt)
            digest = v.sha256(base / 'raw.vtt')
            (base / 'map.json').write_text(json.dumps({'source': {'sha256': digest}, 'output': {'sha256': digest}}))
            common = {'id': 'sha256:' + digest, 'sha256': digest, 'track_id': 'fixture:pt'}
            manifest = {'material_id': 'fixture:material', 'extraction_id': 'fixture:v1', 'source': {'title': 'Fixture', 'url': 'https://example.invalid/fixture'}, 'files': [
                {**common, 'path': 'raw.vtt', 'representation': 'source'},
                {**common, 'path': 'readable.vtt', 'representation': 'readable', 'derived_from': 'sha256:' + digest, 'language': 'pt', 'generation': 'automatic_transcription'},
                {'path': 'map.json', 'sha256': v.sha256(base / 'map.json'), 'output_file_id': 'sha256:' + digest, 'track_id': 'fixture:pt'}]}
            (base / 'manifest.json').write_text(json.dumps(manifest))
            output = base / 'input.json'
            command = [sys.executable, str(ROOT / 'tools/transcript-categorization/prepare.py'), '--source-root', str(base), '--transcript', 'readable.vtt', '--output', str(output)]
            result = subprocess.run(command, capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            original = output.read_bytes()
            self.assertEqual(json.loads(original)['source']['raw_path'], 'raw.vtt')
            repeated = subprocess.run(command, capture_output=True, text=True)
            self.assertNotEqual(repeated.returncode, 0)
            self.assertEqual(original, output.read_bytes())
            (base / 'raw.vtt').write_text('Arquivo adulterado')
            corrupted = subprocess.run(command[:-1] + [str(base / 'new.json')], capture_output=True, text=True)
            self.assertNotEqual(corrupted.returncode, 0)
            self.assertFalse((base / 'new.json').exists())

    def test_rejects_path_escape(self):
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaisesRegex(ValueError, 'fora da fonte'):
                v.local_file(Path(directory), '../outside.vtt')

    def test_rejects_tampered_source(self):
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory)
            (base / 'fixture.vtt').write_text('WEBVTT\n\n00:00:00.000 --> 00:00:01.000\nTeste autoral.\n')
            self.data['source']['transcript_path'] = 'fixture.vtt'
            with self.assertRaisesRegex(ValueError, 'Hash divergente'):
                v.validate_source(self.data, base)


if __name__ == '__main__':
    unittest.main()
