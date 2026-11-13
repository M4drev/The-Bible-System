#!/usr/bin/env python3
"""Validação local T08; não detecta citações nem importa conteúdo no aplicativo."""
import argparse
import hashlib
import json
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[2]
SCHEMA = ROOT / 'skills/categorize-transcript/references/output-v1.schema.json'


def require(condition, message):
    if not condition:
        raise ValueError(message)


def validate_shape(value, schema, path='$'):
    """Subconjunto usado pelo schema v1 fechado, sem dependências externas."""
    types = {'object': dict, 'array': list, 'string': str, 'integer': int,
             'boolean': bool, 'null': type(None)}
    if 'type' in schema:
        names = schema['type'] if isinstance(schema['type'], list) else [schema['type']]
        require(any(type(value) is types[n] for n in names), f'{path}: tipo inválido')
    if 'const' in schema:
        require(type(value) is type(schema['const']) and value == schema['const'], f'{path}: constante inválida')
    if 'enum' in schema:
        require(value in schema['enum'], f'{path}: opção inválida')
    if isinstance(value, dict):
        require(set(schema.get('required', [])) <= value.keys(), f'{path}: campos obrigatórios ausentes')
        props = schema.get('properties', {})
        require(schema.get('additionalProperties', True) or value.keys() <= props.keys(), f'{path}: campos desconhecidos')
        for key, item in value.items():
            if key in props:
                validate_shape(item, props[key], f'{path}.{key}')
    elif isinstance(value, list):
        require(len(value) >= schema.get('minItems', 0), f'{path}: lista curta')
        require(len(value) <= schema.get('maxItems', len(value)), f'{path}: lista longa')
        for i, item in enumerate(value):
            validate_shape(item, schema.get('items', {}), f'{path}[{i}]')
    elif isinstance(value, str):
        require(len(value) >= schema.get('minLength', 0), f'{path}: texto vazio')
        require('pattern' not in schema or re.search(schema['pattern'], value), f'{path}: padrão inválido')
    elif type(value) is int:
        require(value >= schema.get('minimum', value), f'{path}: número abaixo do mínimo')


def sha256(path):
    digest = hashlib.sha256()
    with path.open('rb') as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b''):
            digest.update(chunk)
    return digest.hexdigest()


def local_file(base, name):
    path = (base / name).resolve()
    require(path.is_relative_to(base.resolve()), f'Caminho fora da fonte: {name}')
    require(path.is_file(), f'Arquivo ausente: {name}')
    return path


def read_cues(path):
    text = path.read_text(encoding='utf-8-sig')
    require(text.startswith('WEBVTT'), 'Fonte não é WEBVTT')
    cues = []
    def milliseconds(stamp):
        h, m, rest = stamp.split(':')
        seconds, ms = rest.split('.')
        require(int(m) < 60 and int(seconds) < 60, 'Timestamp inválido')
        return ((int(h) * 60 + int(m)) * 60 + int(seconds)) * 1000 + int(ms)
    for block in re.split(r'\n\n+', text.replace('\r\n', '\n').strip()):
        if '-->' not in block:
            continue
        lines = block.splitlines()
        index = next(i for i, line in enumerate(lines) if '-->' in line)
        match = re.fullmatch(r'(\d{2,}:\d{2}:\d{2}\.\d{3}) --> (\d{2,}:\d{2}:\d{2}\.\d{3})(?:[ \t]+[^\n]+)?', lines[index])
        require(match is not None, 'Cue inválido')
        start, end = map(milliseconds, match.groups())
        require(start < end and (not cues or start >= cues[-1]['start_ms']), 'Ordem temporal inválida')
        cues.append({'start_ms': start, 'end_ms': end, 'text': '\n'.join(lines[index + 1:])})
    require(cues, 'VTT sem cues')
    return cues


def validate_relations(data, cues):
    ids = set()
    tables = {}
    for name in ('contexts', 'marks', 'occurrences', 'themes', 'theme_links', 'people', 'person_material_links'):
        tables[name] = {}
        for item in data[name]:
            require(item['id'] not in ids, f'ID duplicado: {item["id"]}')
            ids.add(item['id'])
            tables[name][item['id']] = item
    def selector(value, container=None):
        first, last = value
        require(1 <= first <= last <= len(cues), f'Seletor fora da faixa: {value}')
        if container:
            require(container[0] <= first <= last <= container[1], f'Seletor fora do contexto: {value}')
    coverage = data['coverage']
    require((coverage['first_cue'], coverage['last_cue']) == (1, len(cues)), 'Cobertura declarada incompleta')
    covered = set()
    for context in data['contexts']:
        selector(context['selector'])
        covered.update(range(context['selector'][0], context['selector'][1] + 1))
        previous = context['resumes_context_id']
        seen = {context['id']}
        while previous is not None:
            require(previous in tables['contexts'] and previous not in seen, 'Retomada ausente ou cíclica')
            seen.add(previous)
            previous = tables['contexts'][previous]['resumes_context_id']
    require(len(covered) == len(cues), 'Há cues sem contexto')
    for mark in data['marks']:
        require(mark['context_id'] in tables['contexts'], 'Contexto da marcação ausente')
        selector(mark['selector'], tables['contexts'][mark['context_id']]['selector'])
    for occurrence in data['occurrences']:
        require(occurrence['mark_id'] in tables['marks'], 'Marcação da ocorrência ausente')
        require(tables['marks'][occurrence['mark_id']]['kind'] in ('citation', 'resumption'), 'Tipo de marcação incompatível')
        targets = occurrence['targets']
        mode = occurrence['target_mode']
        require((len(targets) == 1) if mode == 'single' else len(targets) >= 2, 'Cardinalidade de alvos inválida')
        for target in targets:
            require(target['id'] not in ids, 'ID de alvo duplicado')
            ids.add(target['id'])
            require(mode != 'alternatives' or target['certainty'] == 'candidate', 'Alternativa apresentada como certa')
            if target['scope'] == 'book':
                require(target['start'] is None and target['end'] is None, 'Livro com coordenadas indevidas')
            else:
                require(target['start'] is not None and target['end'] is not None, 'Coordenadas ausentes')
                a, b = target['start'], target['end']
                require(a['chapter'] <= b['chapter'], 'Capítulos invertidos')
                if target['scope'] == 'chapter':
                    require(a['verse'] is None and b['verse'] is None, 'Capítulo com versículo indevido')
                else:
                    require(a['verse'] is not None and b['verse'] is not None, 'Versículos ausentes')
                    if a['chapter'] == b['chapter'] and a['verse'].isdigit() and b['verse'].isdigit():
                        require(int(a['verse']) <= int(b['verse']), 'Versículos invertidos')
    used_marks = {o['mark_id'] for o in data['occurrences']}
    require(all(m['kind'] != 'citation' or m['id'] in used_marks for m in data['marks']), 'Citação sem ocorrência')
    for link in data['theme_links']:
        require(link['theme_id'] in tables['themes'], 'Tema ausente')
        scope = link['scope']
        if scope == 'material':
            require(link['entity_id'] == data['source']['material_id'], 'Material temático ausente')
            selector(link['evidence_selector'])
        else:
            table = tables['contexts' if scope == 'context' else 'marks']
            require(link['entity_id'] in table, 'Escopo temático ausente')
            selector(link['evidence_selector'], table[link['entity_id']]['selector'])
    for link in data['person_material_links']:
        require(link['person_id'] in tables['people'], 'Pessoa ausente')
        require(link['material_id'] == data['source']['material_id'], 'Material da pessoa ausente')


def validate_source(data, base):
    source = data['source']
    for prefix in ('transcript', 'raw', 'map'):
        path = local_file(base, source[f'{prefix}_path'])
        require(sha256(path) == source[f'{prefix}_sha256'], f'Hash divergente: {prefix}')
    manifest_path = local_file(base, 'manifest.json')
    require(sha256(manifest_path) == source['manifest_sha256'], 'Hash do manifesto divergente')
    manifest = json.loads(manifest_path.read_text())
    require(source['material_id'] == manifest['material_id'] and source['material_version_id'] == manifest['extraction_id'], 'Material/versão divergem da obtenção')
    require(source['title'] == manifest['source']['title'] and source['url'] == manifest['source']['url'], 'Título/origem divergem do manifesto')
    asset = next((f for f in manifest['files'] if f['path'] == source['transcript_path']), None)
    require(asset is not None, 'Faixa ausente do manifesto')
    for key in ('track_id', 'language', 'generation', 'representation'):
        require(asset[key] == source[key], f'Metadado divergente: {key}')
    require(asset['sha256'] == source['transcript_sha256'] and asset['derived_from'] == 'sha256:' + source['raw_sha256'], 'Linhagem divergente')
    cues = read_cues(local_file(base, source['transcript_path']))
    raw = read_cues(local_file(base, source['raw_path']))
    mapping = json.loads(local_file(base, source['map_path']).read_text())
    require(mapping['output']['sha256'] == source['transcript_sha256'] and mapping['source']['sha256'] == source['raw_sha256'], 'Hashes do mapa divergentes')
    require(mapping['output_cue_count'] == len(cues) and mapping['source_cue_count'] == len(raw), 'Contagem do mapa divergente')
    require(len(mapping['cues']) == len(cues), 'Mapa incompleto')
    for i, (cue, mapped) in enumerate(zip(cues, mapping['cues']), 1):
        require(mapped['index'] == i and mapped['start_ms'] == cue['start_ms'] and mapped['end_ms'] == cue['end_ms'], 'Mapa de cues divergente')
        require(mapped['source_cues'] and all(type(n) is int and 1 <= n <= len(raw) for n in mapped['source_cues']), 'Cue bruto inexistente')
    for name, path in [('prompt', ROOT / 'skills/categorize-transcript/SKILL.md'), ('contract', ROOT / 'skills/categorize-transcript/references/output-v1.md')]:
        require(sha256(path) == data['processing'][f'{name}_sha256'], f'{name}: versão de processamento divergente')
    return cues


def check_corpus(data, package):
    """Confere disponibilidade do endereço, sem declarar equivalência de versificação."""
    manifest = json.loads((package / 'manifest.json').read_text())
    chapters, verses, books = set(), set(), set()
    with (package / 'records.jsonl').open() as stream:
        for line in stream:
            row = json.loads(line)
            if row['type'] == 'book':
                books.add(row['code'])
            elif row['type'] == 'chapter':
                chapters.add((row['book_code'], row['number']))
            elif row['type'] == 'verse':
                verses.add((row['book_code'], row['chapter'], str(row['label'])))
    unresolved = []
    unavailable = []
    count = 0
    for occurrence in data['occurrences']:
        for target in occurrence['targets']:
            book = target['book_id']
            count += 1
            if book not in books:
                unavailable.append(target['id'])
                continue
            for pos in (target['start'], target['end']):
                if pos:
                    require((book, pos['chapter']) in chapters, f'Capítulo ausente: {target["id"]}')
                    if pos['verse']:
                        require((book, pos['chapter'], pos['verse']) in verses, f'Versículo ausente: {target["id"]}')
            if target['versification_id'] is not None:
                require(target['versification_id'] == manifest['versification_id'], 'Versificação não disponível para conferência')
            else:
                unresolved.append(target['id'])
    return {'checked_targets': count - len(unavailable), 'unavailable_targets': unavailable, 'corpus_snapshot': manifest['snapshot_id'],
            'corpus_versification': manifest['versification_id'], 'unmapped_targets': unresolved}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('analysis', type=Path)
    parser.add_argument('--source-root', type=Path, required=True)
    parser.add_argument('--corpus', type=Path, required=True)
    args = parser.parse_args()
    try:
        data = json.loads(args.analysis.read_text())
        validate_shape(data, json.loads(SCHEMA.read_text()))
        cues = validate_source(data, args.source_root)
        validate_relations(data, cues)
        result = check_corpus(data, args.corpus)
        print(json.dumps({'valid': True, 'cues': len(cues), **result}, ensure_ascii=False, indent=2))
    except (ValueError, KeyError, OSError, TypeError, StopIteration) as error:
        parser.exit(1, f'Categorização inválida: {error}\n')


if __name__ == '__main__':
    main()
