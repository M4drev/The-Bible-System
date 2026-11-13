#!/usr/bin/env python3
"""Prepara metadados para a skill, sem interpretar ou dividir a transcrição."""
import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import uuid

from validate import ROOT, local_file, require, sha256


def prepare(base, transcript, run_id, previous_revision=None):
    manifest_path = local_file(base, 'manifest.json')
    manifest = json.loads(manifest_path.read_text())
    asset = next((f for f in manifest['files'] if f['path'] == transcript), None)
    require(asset is not None and asset.get('representation') == 'readable', 'Escolha uma faixa readable presente no manifesto')
    provenance = next((f for f in manifest['files'] if f.get('output_file_id') == asset['id'] and f.get('track_id') == asset['track_id']), None)
    require(provenance is not None, 'Mapa de proveniência da faixa ausente')
    raw = next((f for f in manifest['files'] if f.get('id') == asset['derived_from'] and f.get('track_id') == asset['track_id'] and f.get('representation') == 'source'), None)
    require(raw is not None, 'Faixa bruta da mesma origem ausente')
    for entry in (asset, provenance, raw):
        require(sha256(local_file(base, entry['path'])) == entry['sha256'], f'Arquivo diverge do manifesto: {entry["path"]}')
    source = {
        'material_id': manifest['material_id'], 'material_version_id': manifest['extraction_id'],
        'title': manifest['source']['title'], 'url': manifest['source']['url'],
        'transcript_path': asset['path'], 'transcript_sha256': asset['sha256'],
        **{key: asset[key] for key in ('track_id', 'language', 'generation', 'representation')},
        'raw_path': raw['path'], 'raw_sha256': raw['sha256'],
        'map_path': provenance['path'], 'map_sha256': provenance['sha256'],
        'manifest_sha256': sha256(manifest_path), 'distribution_permission': 'not_verified',
        'media_alignment': 'unverified',
    }
    processing = {
        'id': run_id, 'method': 'codex-whole-transcript', 'model': None,
        'prompt_sha256': sha256(ROOT / 'skills/categorize-transcript/SKILL.md'),
        'contract_sha256': sha256(ROOT / 'skills/categorize-transcript/references/output-v1.md'),
        'created_at': datetime.now(timezone.utc).isoformat(),
        'previous_revision': previous_revision, 'audio_reviewed': False,
    }
    return {'source': source, 'processing': processing}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source-root', type=Path, required=True)
    parser.add_argument('--transcript', required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--run-id', default='tbs:processing:' + uuid.uuid4().hex)
    parser.add_argument('--previous-revision')
    args = parser.parse_args()
    try:
        data = prepare(args.source_root, args.transcript, args.run_id, args.previous_revision)
        with args.output.open('x', encoding='utf-8') as stream:
            stream.write(json.dumps(data, ensure_ascii=False, indent=2) + '\n')
    except (ValueError, KeyError, OSError) as error:
        parser.exit(1, f'Não foi possível preparar a análise: {error}\n')


if __name__ == '__main__':
    main()
