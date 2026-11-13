"""Revisão manual e reconstrução de proveniência com fonte sintética autoral."""
import copy
import importlib.util
import json
from pathlib import Path
import sys
import tempfile
import unittest

from test_validation import analysis, v

sys.path.insert(0, str(v.ROOT / 'tools/transcript-categorization'))
spec = importlib.util.spec_from_file_location('revise_pilot', v.ROOT / 'tools/transcript-categorization/revise_pilot.py')
r = importlib.util.module_from_spec(spec)
spec.loader.exec_module(r)


class RevisionTests(unittest.TestCase):
    def fixture(self, base):
        source = base / 'source'
        source.mkdir()
        vtt = 'WEBVTT\n\n00:00:00.000 --> 00:00:01.000\nTexto autoral.\n\n00:00:01.000 --> 00:00:02.000\nOutro texto.\n\n00:00:02.000 --> 00:00:03.000\nFim sintético.\n'
        for name in ('raw.vtt', 'readable.vtt'):
            (source / name).write_text(vtt)
        digest = v.sha256(source / 'raw.vtt')
        cues = v.read_cues(source / 'raw.vtt')
        mapping = {'source': {'sha256': digest}, 'output': {'sha256': digest},
                   'output_cue_count': 3, 'source_cue_count': 3,
                   'cues': [{'index': i + 1, 'start_ms': c['start_ms'], 'end_ms': c['end_ms'], 'source_cues': [i + 1]} for i, c in enumerate(cues)]}
        (source / 'map.json').write_text(json.dumps(mapping))
        (source / 'manifest.json').write_text('{"extraction_id":"other:version"}')
        data = analysis()
        data['source'].update(transcript_path='readable.vtt', transcript_sha256=digest,
                              raw_path='raw.vtt', raw_sha256=digest, map_path='map.json',
                              map_sha256=v.sha256(source / 'map.json'), generation='automatic_transcription',
                              representation='readable')
        data['processing'].update(prompt_sha256=v.sha256(v.ROOT / 'skills/categorize-transcript/SKILL.md'),
                                  contract_sha256=v.sha256(v.ROOT / 'skills/categorize-transcript/references/output-v2.md'))
        target = data['occurrences'][0]['targets'][0]
        target.update(book_id='1CO', start={'chapter': 12, 'verse': '8'}, end={'chapter': 12, 'verse': '10'})
        (source / 'analysis.json').write_text(json.dumps(data))
        corrections = {'input_sha256': v.sha256(source / 'analysis.json'), 'basis': 'Correção sintética autorizada',
                       'occurrences': {'occ:1': {'verses': ['8', '10'], 'rationale': 'Componentes sintéticos'}}}
        changes = base / 'changes.json'
        changes.write_text(json.dumps(corrections))
        corpus = base / 'corpus'
        corpus.mkdir()
        (corpus / 'manifest.json').write_text(json.dumps({'snapshot_id': 'fixture', 'versification_id': 'fixture:v1'}))
        records = [{'type': 'book', 'code': '1CO'}, {'type': 'chapter', 'book_code': '1CO', 'number': 12}]
        records += [{'type': 'verse', 'book_code': '1CO', 'chapter': 12, 'label': str(n)} for n in (8, 9, 10)]
        (corpus / 'records.jsonl').write_text('\n'.join(json.dumps(record) for record in records))
        return source, changes, corpus

    def test_preserves_originals_separates_changed_targets_and_declares_reconstruction(self):
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory)
            source, changes, corpus = self.fixture(base)
            before = {name: (source / name).read_bytes() for name in ('analysis.json', 'manifest.json')}
            result = r.prepare_revision(source, 'analysis.json', base / 'revision', corpus, changes)
            self.assertTrue(result['validation']['valid'])
            self.assertFalse(result['provenance']['historical_manifest_available'])
            revised = json.loads((base / 'revision/categorization.json').read_text())
            original = json.loads(before['analysis.json'])
            self.assertEqual(revised['processing'], original['processing'])
            occurrence = revised['occurrences'][0]
            self.assertEqual(occurrence['target_mode'], 'components')
            self.assertEqual([t['start']['verse'] for t in occurrence['targets']], ['8', '10'])
            self.assertTrue(all(t['id'] != original['occurrences'][0]['targets'][0]['id'] for t in occurrence['targets']))
            for name, content in before.items():
                self.assertEqual((source / name).read_bytes(), content)
            self.assertEqual((base / 'revision/categorization.original.json').read_bytes(), before['analysis.json'])
            with self.assertRaisesRegex(ValueError, 'já existe'):
                r.prepare_revision(source, 'analysis.json', base / 'revision', corpus, changes)

    def test_rejects_different_analysis_and_tampered_source_without_partial_output(self):
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory)
            source, changes, corpus = self.fixture(base)
            original = (source / 'analysis.json').read_bytes()
            (source / 'analysis.json').write_bytes(original + b' ')
            with self.assertRaisesRegex(ValueError, 'outro JSON'):
                r.prepare_revision(source, 'analysis.json', base / 'revision', corpus, changes)
            (source / 'analysis.json').write_bytes(original)
            (source / 'raw.vtt').write_text('adulterado')
            with self.assertRaisesRegex(ValueError, 'Hash divergente'):
                r.prepare_revision(source, 'analysis.json', base / 'revision', corpus, changes)
            self.assertFalse((base / 'revision').exists())

    def test_unexpected_target_does_not_receive_a_correction(self):
        data = analysis()
        original = copy.deepcopy(data)
        with self.assertRaises(ValueError):
            r.apply_corrections(data, {'occurrences': {'occ:1': {'verses': ['10'], 'rationale': 'Teste'}}})
        self.assertEqual(data, original)


if __name__ == '__main__':
    unittest.main()
