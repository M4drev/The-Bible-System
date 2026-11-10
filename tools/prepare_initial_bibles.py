"""Prepara os dois snapshots USFX fixados para a biblioteca inicial."""
from __future__ import annotations

import hashlib
import json
import re
import zipfile
from collections import Counter
from pathlib import Path
from xml.etree import ElementTree as XML

ROOT = Path(__file__).resolve().parents[1]
FLOWS = {'p', 'q', 'd', 's', 'cl', 'cp'}
NOTES = {'f', 'x', 'rq'}
METADATA = {'h', 'id', 'ide', 'toc'}
ALLOWED = FLOWS | NOTES | METADATA | {
    'book', 'c', 'v', 've', 'b', 'add', 'wj', 'wh', 'bk', 'qs', 'fr', 'ft',
    'fq', 'fqa', 'fl', 'xo', 'xt', 'ref',
}


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def compact(text: str) -> str:
    return re.sub(r'\s+', ' ', text).strip()


def book_records(book: XML.Element, name: dict, order: int) -> list[dict]:
    """A ordem vem dos marcadores da fonte; capítulos/versos não são contêineres."""
    code = book.attrib['id']
    chapter = None
    ordinal = 0
    chapters: set[int] = set()
    labels: set[str] = set()
    note_ordinals: set[int] = set()
    flow = 'p'
    paragraph_start = True
    verse = None
    body: list[str] = []
    block: list[str] = []
    result = [{'type': 'book', 'code': code, 'ordinal': order, **name}]
    unknown = {node.tag for node in book.iter()} - ALLOWED
    if unknown:
        raise ValueError(f'Marcadores USFX não revisados em {code}: {sorted(unknown)}')

    def append(text: str | None):
        if text:
            (body if verse is not None else block).append(text)

    def flush_block():
        text = compact(''.join(block))
        if text:
            result.append(dict(type='block', book_code=code, chapter=chapter,
                               before_verse_ordinal=ordinal + 1, style=flow, text=text))
        block.clear()

    def visit(node: XML.Element):
        nonlocal chapter, ordinal, flow, verse, paragraph_start
        tag = node.tag
        if tag in METADATA:
            return
        if tag in NOTES:
            if verse is not None and tag == "f" and compact("".join(node.itertext())):
                note_ordinals.add(verse["ordinal"])
            result.append(dict(type='note', book_code=code, chapter=chapter,
                               verse_ordinal=verse['ordinal'] if verse else None,
                               kind=tag, caller=node.get('caller', ''),
                               text=compact(''.join(node.itertext()))))
            return
        if tag == 'c':
            if verse is not None:
                raise ValueError(f'Capítulo iniciado antes do fim do verso em {code}.')
            flush_block()
            source_label = node.attrib['id']
            if not source_label.isdecimal() or int(source_label) < 1:
                raise ValueError(f'Capítulo inválido em {code}: {source_label}')
            chapter = int(source_label)
            if chapter in chapters:
                raise ValueError(f'Capítulo repetido em {code}: {chapter}')
            chapters.add(chapter)
            labels.clear()
            note_ordinals.clear()
            ordinal = 0
            paragraph_start = True
            result.append(dict(type='chapter', book_code=code, number=chapter,
                               source_label=source_label, ordinal=len(chapters)))
            return
        if tag == 'v':
            if verse is not None or chapter is None:
                raise ValueError(f'Verso iniciado fora do capítulo ou sem fim anterior em {code}.')
            flush_block()
            label = node.attrib['id']
            if not label or label in labels:
                raise ValueError(f'Label vazio/duplicado: {code}/{chapter}/{label}')
            labels.add(label)
            ordinal += 1
            verse = dict(type='verse', book_code=code, chapter=chapter, label=label,
                         ordinal=ordinal, style=flow, paragraph_start=paragraph_start,
                         source_locator=node.attrib['bcv'])
            paragraph_start = False
            return
        if tag == 've':
            if verse is None:
                raise ValueError(f'Fim de verso sem início em {code}/{chapter}.')
            paragraphs = [compact(text) for text in ''.join(body).split('\0')]
            text = '\n'.join(part for part in paragraphs if part)
            if not text and ordinal not in note_ordinals:
                raise ValueError(f'Verso vazio sem nota: {verse["source_locator"]}')
            result.append({**verse, 'text': text or None})
            verse = None
            body.clear()
            return
        prior_flow = flow
        if tag in FLOWS or tag == 'b':
            flush_block()
            flow = node.get('style', tag)
            paragraph_start = True
            if verse is not None:
                body.append('\0')
        append(node.text)
        for child in node:
            visit(child)
            append(child.tail)
        if tag in FLOWS or tag == 'b':
            flush_block()
            flow = prior_flow
    visit(book)
    if verse is not None:
        raise ValueError(f'Verso não encerrado em {code}.')
    flush_block()
    return result


SOURCES = {
    'blivre': ('porbr2018', 'cf13631e6f9f1378d2298d300862d38dfa5bce02deef1eeb1c5006c1c5084597', 'Bíblia Livre', 'BLIVRE', 'CC-BY-4.0'),
    'bpm': ('porbrbsl', '0e9e168ae34e8a38b98c21186706de04f76013597a5a311b461abc2afe3d2df2', 'Bíblia Portuguesa Mundial', 'BPM', 'Public Domain'),
}
PROTESTANT = 'GEN EXO LEV NUM DEU JOS JDG RUT 1SA 2SA 1KI 2KI 1CH 2CH EZR NEH EST JOB PSA PRO ECC SNG ISA JER LAM EZK DAN HOS JOL AMO OBA JON MIC NAM HAB ZEP HAG ZEC MAL MAT MRK LUK JHN ACT ROM 1CO 2CO GAL EPH PHP COL 1TH 2TH 1TI 2TI TIT PHM HEB JAS 1PE 2PE 1JN 2JN 3JN JUD REV'.split()
CATHOLIC = 'GEN EXO LEV NUM DEU JOS JDG RUT 1SA 2SA 1KI 2KI 1CH 2CH EZR NEH TOB JDT EST 1MA 2MA JOB PSA PRO ECC SNG WIS SIR ISA JER LAM BAR EZK DAN HOS JOL AMO OBA JON MIC NAM HAB ZEP HAG ZEC MAL MAT MRK LUK JHN ACT ROM 1CO 2CO GAL EPH PHP COL 1TH 2TH 1TI 2TI TIT PHM HEB JAS 1PE 2PE 1JN 2JN 3JN JUD REV'.split()


def write_json(path: Path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')


def prepare(edition: str):
    source_id, expected, title, abbreviation, rights = SOURCES[edition]
    source = ROOT / 'content' / 'sources' / f'{source_id}_usfx.zip'
    if digest(source.read_bytes()) != expected:
        raise ValueError(f'Snapshot alterado: {source.name}')
    target = ROOT / 'content' / 'packages' / edition
    target.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(source) as archive:
        metadata = XML.fromstring(archive.read(f'{source_id}metadata.xml'))
        names = {b.attrib['code']: {'title': b.findtext('short'), 'abbreviation': b.findtext('abbr')}
                 for b in metadata.findall('./bookNames/book')}
        notice = metadata.findtext('./copyright') or ''
        (target / 'source-notice.txt').write_text(notice, encoding='utf-8')
        credits = (f'{title} ({abbreviation})\nFonte: https://ebible.org/{source_id}/\n'
                   f'Condições declaradas: {rights}\nSnapshot original SHA-256: {expected}\n'
                   'Conversão: espaços XML normalizados; notas e títulos separados.\n')
        if edition == 'blivre':
            credits += ('Copyright © 2018 Diego Santos, Mario Sérgio e Marco Teles. '
                        'Edição Textus Receptus, fevereiro de 2018.\n'
                        'https://creativecommons.org/licenses/by/4.0/\n')
        else:
            credits += ('Rascunho em revisão. A edição não representa aprovação eclesiástica.\n'
                        'Ester e Daniel gregos mantêm as referências da fonte.\n')
        (target / 'credits.txt').write_text(credits, encoding='utf-8')
        coverage = {}
        counts = Counter()
        with archive.open(f'{source_id}_usfx.xml') as stream, (target / 'records.jsonl').open('w', encoding='utf-8') as output:
            root = None
            for event, node in XML.iterparse(stream, events=('start', 'end')):
                if root is None:
                    root = node
                if event != 'end' or node.tag != 'book':
                    continue
                code = node.attrib['id']
                if code in coverage:
                    raise ValueError(f'Livro duplicado: {code}')
                rows = book_records(node, names[code], len(coverage) + 1)
                summary = Counter(row['type'] for row in rows)
                coverage[code] = {'chapters': summary['chapter'], 'verses': summary['verse'],
                                  'note_only': sum(row['type'] == 'verse' and row['text'] is None for row in rows)}
                counts.update(summary)
                for row in rows:
                    output.write(json.dumps(row, ensure_ascii=False, separators=(',', ':')) + '\n')
                root.remove(node)
    profiles = [{'id': key, 'title': label, 'books': [
        {'book_id': code, 'source_code': {'EST': 'ESG', 'DAN': 'DAG'}.get(code, code)
         if edition == 'bpm' and key == 'catholic' else code} for code in books]}
        for key, label, books in [('protestant', 'Protestante', PROTESTANT), ('catholic', 'Católico', CATHOLIC)]]
    write_json(target / 'canon-profiles.json', profiles)
    files = [{'path': name, 'bytes': (target / name).stat().st_size,
              'sha256': digest((target / name).read_bytes())}
             for name in ['records.jsonl', 'credits.txt', 'source-notice.txt', 'canon-profiles.json']]
    write_json(target / 'manifest.json', {
        'schema_version': 1, 'package_id': f'tbs:{edition}', 'package_version': 1,
        'edition_id': edition, 'snapshot_id': expected, 'title': title, 'abbreviation': abbreviation,
        'language': 'pt-BR', 'editorial_status': 'draft' if edition == 'bpm' else 'published',
        'versification_id': f'ebible:{source_id}:{expected[:12]}',
        'source': {'url': f'https://www.ebible.org/Scriptures/{source_id}_usfx.zip',
                   'sha256': expected, 'bytes': source.stat().st_size},
        'rights': rights, 'coverage': coverage, 'records': dict(counts), 'files': files,
        'mappings': [], 'preparation': {'recipe': 'tools/prepare_initial_bibles.py', 'version': 1},
    })
    print(edition, dict(counts))


if __name__ == '__main__':
    for edition_id in SOURCES:
        prepare(edition_id)
