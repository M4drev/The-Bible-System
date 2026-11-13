#!/usr/bin/env python3
"""Prepara revisão local auditável do piloto T08, preservando os originais.

Não reexecuta IA, não obtém conteúdo e não certifica sincronização de mídia.
"""
import argparse
from copy import deepcopy
from datetime import datetime, timezone
import json
from pathlib import Path
import shutil
import tempfile
import uuid

from validate import (ROOT, SCHEMA, check_corpus, local_file, require, sha256,
                      validate_relations, validate_shape, validate_source)

DEFAULT_CORRECTIONS = Path(__file__).with_name('pilot-corrections.json')


def write_json(path, value):
    with path.open('x', encoding='utf-8') as stream:
        stream.write(json.dumps(value, ensure_ascii=False, indent=2) + '\n')


def apply_corrections(original, corrections):
    data = deepcopy(original)
    changes = []
    for occurrence_id, correction in corrections['occurrences'].items():
        occurrence = next(o for o in data['occurrences'] if o['id'] == occurrence_id)
        before = deepcopy(occurrence)
        require(len(occurrence['targets']) == 1, 'Correção exige alvo original único')
        old_target = occurrence['targets'][0]
        require(old_target['book_id'] == '1CO' and old_target['start'] == {'chapter': 12, 'verse': '8'}
                and old_target['end'] == {'chapter': 12, 'verse': '10'}, 'Alvo original inesperado')
        # Alvo modificado recebe outro ID: feedback do intervalo anterior não o aprova.
        occurrence['targets'] = []
        for verse in correction['verses']:
            target = deepcopy(old_target)
            target['id'] = occurrence_id + ':target:t09-12-' + verse
            target['start'] = target['end'] = {'chapter': 12, 'verse': verse}
            occurrence['targets'].append(target)
        occurrence['target_mode'] = 'single' if len(occurrence['targets']) == 1 else 'components'
        occurrence['rationale'] = correction['rationale']
        changes.append({'entity_id': occurrence_id, 'before': before, 'after': deepcopy(occurrence)})
    return data, changes


def prepare_revision(base, analysis, destination, corpus, corrections_path=DEFAULT_CORRECTIONS):
    base, destination = base.resolve(), destination.absolute()
    require(not destination.exists(), 'O destino já existe; escolha outra revisão')
    require(destination.parent.is_dir(), 'A pasta pai do destino deve existir')
    require(not base.is_relative_to(destination), 'O destino não pode conter a fonte')
    original_path = local_file(base, analysis)
    original_hash = sha256(original_path)
    corrections = json.loads(corrections_path.read_text())
    require(original_hash == corrections['input_sha256'], 'As correções pertencem a outro JSON; não aplicar por ordinal')
    original = json.loads(original_path.read_text())
    schema = json.loads(SCHEMA.read_text())
    validate_shape(original, schema)
    data, changes = apply_corrections(original, corrections)
    source = data['source']
    source_files = []
    for prefix in ('transcript', 'raw', 'map'):
        path = local_file(base, source[f'{prefix}_path'])
        require(sha256(path) == source[f'{prefix}_sha256'], f'Hash divergente: {prefix}')
        source_files.append((path, source[f'{prefix}_path']))
    # Inventário observado agora, nunca reutilizando hashes da outra obtenção.
    media = []
    for relative, kind in [('audio/content.mp3', 'audio'), ('video/content.mkv', 'video')]:
        if (base / relative).exists():
            path = local_file(base, relative)
            media.append({'path': str(path), 'kind': kind, 'sha256': sha256(path),
                          'size_bytes': path.stat().st_size, 'alignment': 'unverified'})
    observed_manifest = local_file(base, 'manifest.json')
    provenance = {
        'kind': 'local_reconstruction',
        'created_at': datetime.now(timezone.utc).isoformat(),
        'original_analysis_sha256': original_hash,
        'historical_manifest_sha256': original['source']['manifest_sha256'],
        'historical_manifest_available': False,
        'observed_manifest_sha256': sha256(observed_manifest),
        'note': 'Reconstrução local autorizada; a identidade histórica da obtenção é declarada pelo JSON anterior, não recuperada de seu manifesto original. Não certifica licença ou alinhamento de mídia.',
    }
    manifest = {
        'schema_version': 1, 'material_id': source['material_id'],
        'extraction_id': source['material_version_id'],
        'source': {'title': source['title'], 'url': source['url']},
        'provenance': provenance,
        'files': [{
            'path': source['transcript_path'], 'sha256': source['transcript_sha256'],
            'derived_from': 'sha256:' + source['raw_sha256'],
            **{k: source[k] for k in ('track_id', 'language', 'generation', 'representation')},
        }],
    }
    staging = Path(tempfile.mkdtemp(prefix='.t09-revision-', dir=destination.parent))
    try:
        for path, relative in source_files:
            target = staging / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(path, target)
        shutil.copyfile(original_path, staging / 'categorization.original.json')
        shutil.copyfile(observed_manifest, staging / 'manifest.observed.json')
        write_json(staging / 'manifest.json', manifest)
        source['manifest_sha256'] = sha256(staging / 'manifest.json')
        data['issues'].append('Revisão manual local da T09: ver revision.json para correções e manifesto explicitamente reconstruído. As pendências históricas acima descrevem o original preservado. Não houve nova análise por IA.')
        write_json(staging / 'categorization.json', data)
        validate_shape(data, schema)
        cues = validate_source(data, staging)
        validate_relations(data, cues)
        result = check_corpus(data, corpus)
        revision = {
            'format': 'tbs.local-pilot-revision', 'schema_version': 1,
            'id': 'tbs:manual-revision:' + uuid.uuid4().hex,
            'basis': corrections['basis'], 'provenance': provenance,
            'original_processing_id': original['processing']['id'],
            'corrections_sha256': sha256(corrections_path),
            'analysis_sha256': sha256(staging / 'categorization.json'),
            'changes': changes, 'media': media,
            'validation': {'valid': True, 'cues': len(cues), **result},
        }
        write_json(staging / 'revision.json', revision)
        # Entrada restrita do piloto T09: texto uma vez por cue, nunca por resultado.
        write_json(staging / 'consultation.json', {
            'format': 'tbs.local-consultation', 'schema_version': 2,
            'revision_id': revision['id'], 'analysis_sha256': revision['analysis_sha256'],
            'source': data['source'], 'processing': data['processing'],
            **{key: data[key] for key in ('contexts', 'marks', 'occurrences',
                                         'people', 'person_material_links')},
            'cues': cues, 'media': media,
            'notes': [provenance['note'], 'Correspondência bíblica não verificada. Edição e versificação citadas desconhecidas.',
                      'Faixa automática; fim da fonte interrompido. Alinhamento de áudio/vídeo não verificado.'],
        })
        staging.rename(destination)
        return revision
    finally:
        if staging.exists():
            shutil.rmtree(staging)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source-root', type=Path, required=True)
    parser.add_argument('--analysis', default='categorization.t08.json')
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--corpus', type=Path, default=ROOT / 'content/packages/blivre')
    args = parser.parse_args()
    try:
        revision = prepare_revision(args.source_root, args.analysis, args.output, args.corpus)
        print(json.dumps({'revision': revision['id'], 'valid': True,
                          'cues': revision['validation']['cues'],
                          'targets': revision['validation']['checked_targets'],
                          'output': str(args.output)}, ensure_ascii=False, indent=2))
    except (ValueError, KeyError, OSError, TypeError, StopIteration) as error:
        parser.exit(1, f'Não foi possível preparar a revisão: {error}\n')


if __name__ == '__main__':
    main()
