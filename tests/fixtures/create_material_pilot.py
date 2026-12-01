#!/usr/bin/env python3
"""Fixture autoral da consulta v2; tom e vídeo sólido não representam uma pregação."""
import argparse
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'tests/categorization'))
from test_validation import analysis, v  # noqa: E402


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + '\n')


def create(output):
    output.mkdir(parents=True, exist_ok=False)
    first_context_count = 125
    count = first_context_count + 1
    def stamp(second):
        return f'00:{second // 60:02d}:{second % 60:02d}.000'
    vtt = 'WEBVTT\n\n' + '\n\n'.join(
        f'{stamp(i)} --> {stamp(i + 1)}\nÂnimo no exemplo sintético {i + 1}. Josué 1:9.'
        for i in range(count)) + '\n'
    for name in ('readable.vtt', 'raw.vtt'):
        (output / name).write_text(vtt)
    cues = v.read_cues(output / 'readable.vtt')
    text_hash = digest(output / 'readable.vtt')
    write(output / 'map.json', {'source': {'sha256': text_hash}, 'output': {'sha256': text_hash},
        'source_cue_count': count, 'output_cue_count': count,
        'cues': [{'index': i + 1, 'source_cues': [i + 1], **{k: c[k] for k in ('start_ms', 'end_ms')}} for i, c in enumerate(cues)]})
    material_id, version = 'fixture:study-material', 'fixture:version:2'
    title, url = 'Material sintético para testar a consulta', 'https://example.invalid/fixture'
    write(output / 'manifest.json', {'schema_version': 1, 'material_id': material_id, 'extraction_id': version,
        'source': {'title': title, 'url': url}, 'files': [{'path': 'readable.vtt', 'track_id': 'fixture:pt',
        'language': 'pt', 'generation': 'automatic_transcription', 'representation': 'readable',
        'sha256': text_hash, 'derived_from': 'sha256:' + text_hash}]})
    data = analysis()
    data['source'].update(material_id=material_id, material_version_id=version, title=title, url=url,
        transcript_path='readable.vtt', raw_path='raw.vtt', map_path='map.json',
        transcript_sha256=text_hash, raw_sha256=text_hash, map_sha256=digest(output / 'map.json'),
        manifest_sha256=digest(output / 'manifest.json'), language='pt', generation='automatic_transcription',
        track_id='fixture:pt', representation='readable')
    data['processing'].update(id='fixture:processing:2', created_at='2026-11-13',
        prompt_sha256=digest(ROOT / 'skills/categorize-transcript/SKILL.md'),
        contract_sha256=digest(ROOT / 'skills/categorize-transcript/references/output-v2.md'))
    data['coverage'].update(last_cue=count, source_ending='complete')
    data['contexts'][0].update(selector=[1, first_context_count], title='Convite à leitura bíblica, Josué e oração — exemplo sintético',
        summary='Fixture autoral de navegação, sem atribuição a um professor real.')
    data['contexts'].append({'id': 'ctx:closing', 'selector': [count, count],
        'title': 'Fechamento do mesmo material', 'summary': 'Segundo contexto da mesma fonte sintética.',
        'categories': ['other'], 'resumes_context_id': None})
    data['marks'].append({'id': 'mark:testimony', 'context_id': 'ctx:1', 'selector': [90, 91],
        'kind': 'testimony', 'title': 'Relato sintético para navegação'})
    data['marks'][1]['selector'] = [100, 100]
    repeated = deepcopy(data['occurrences'][0])
    repeated.update(id='occ:2', mark_id='mark:2')
    repeated['targets'][0]['id'] = 'occ:2:target:1'
    data['occurrences'].append(repeated)
    data['people'] = [{'id': 'fixture:person', 'name': 'Professor de teste', 'aliases': [], 'links': []}]
    data['person_material_links'] = [{'id': 'fixture:person-link', 'person_id': 'fixture:person',
        'material_id': material_id, 'role': 'teacher', 'basis': 'user_metadata', 'note': 'Identidade sintética autoral.'}]
    v.validate_shape(data, json.loads(v.SCHEMA.read_text()))
    v.validate_source(data, output)
    v.validate_relations(data, cues)
    write(output / 'categorization.json', data)
    # São sinais sintéticos para verificar transporte/seek; não certificam fala/VTT.
    subprocess.run(['ffmpeg', '-v', 'error', '-nostdin', '-f', 'lavfi', '-i', 'sine=frequency=220:sample_rate=24000',
        '-t', str(count), '-c:a', 'libmp3lame', '-b:a', '32k', str(output / 'audio.mp3')], check=True)
    subprocess.run(['ffmpeg', '-v', 'error', '-nostdin', '-f', 'lavfi', '-i', 'color=c=0x1348dc:s=160x90:r=1',
        '-f', 'lavfi', '-i', 'sine=frequency=220:sample_rate=24000', '-t', str(count),
        '-c:v', 'libaom-av1', '-cpu-used', '8', '-crf', '50', '-threads', '2', '-c:a', 'libopus', '-b:a', '24k',
        str(output / 'video.mkv')], check=True)
    media = [{'kind': kind, 'path': str((output / name).resolve()), 'sha256': digest(output / name),
        'size_bytes': (output / name).stat().st_size, 'alignment': 'unverified'}
        for kind, name in [('audio', 'audio.mp3'), ('video', 'video.mkv')]]
    write(output / 'consultation.json', {'format': 'tbs.local-consultation', 'schema_version': 2,
        'revision_id': 'fixture:revision:2', 'analysis_sha256': digest(output / 'categorization.json'),
        **{k: data[k] for k in ('source', 'processing', 'contexts', 'marks', 'occurrences', 'people', 'person_material_links')},
        'cues': cues, 'media': media, 'notes': ['Dados autorais sintéticos. Tom e vídeo de cor sólida; não há fala humana.']})


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    create(parser.parse_args().output)
