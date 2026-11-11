import assert from 'node:assert/strict';
import { test } from 'node:test';
import { resolvePassage } from '../src/features/bible/application/resolvePassage.ts';

const a = { id: 'fixture:a', snapshot: 'fixture:a:1', versificationId: 'fixture:a' };
const b = { id: 'fixture:b', snapshot: 'fixture:b:1', versificationId: 'fixture:b' };
const verse = (edition, verseLabel, bookId = 'SYN') => ({
  versificationId: edition.versificationId, bookId, scope: 'verse', position: { chapter: 1, verseLabel },
});
const first = verse(a, '1');
const second = verse(a, '2');
const joined = verse(b, '1-2');
const fixture = {
  async listCatalog() { return { books: [{ id: 'ALIAS', sourceCode: 'SYN', title: 'Livro artificial' }] }; },
  async listChapters() { return [{ number: 1 }]; },
  async referenceExists(location, labels) {
    assert.equal(location.bookId, 'ALIAS');
    return location.chapter === 1 && labels.every((label) => label !== '99');
  },
};
const explicit = { source: [first, second], target: [joined], evidence: 'fixture:editorial' };

test('preserva a referência só na mesma versificação e com cobertura', async () => {
  assert.deepEqual(await resolvePassage(first, a, 'fixture:canon', fixture), {
    status: 'resolved', editionId: a.id, references: [first], mapping: 'same_versification',
  });
  for (const absent of [verse(a, '99'), verse(a, '1', 'VARIANT')]) {
    assert.deepEqual(await resolvePassage(absent, a, 'fixture:canon', fixture), {
      status: 'unresolved', reason: 'missing_content',
    });
  }
  assert.deepEqual(await resolvePassage(first, b, 'fixture:canon', fixture), {
    status: 'unresolved', reason: 'unknown_mapping',
  });
});

test('mantém todos os alvos nas direções 1:N e N:1 e distingue ambiguidade', async () => {
  assert.deepEqual(await resolvePassage(joined, a, 'fixture:canon', fixture, [
    explicit, { ...explicit, source: [second, first], evidence: 'fixture:revisao' },
  ]), {
    status: 'resolved', editionId: a.id, references: [first, second],
    mapping: 'verified_mapping', evidence: ['fixture:editorial', 'fixture:revisao'],
  });
  assert.deepEqual((await resolvePassage(second, b, 'fixture:canon', fixture, [explicit])).references, [joined]);
  assert.deepEqual(await resolvePassage(second, b, 'fixture:canon', fixture, [
    explicit, { ...explicit, target: [verse(b, '2')] },
  ]), { status: 'unresolved', reason: 'ambiguous_mapping' });
  assert.deepEqual(await resolvePassage(second, b, 'fixture:canon', fixture, [
    { ...explicit, evidence: '' },
  ]), { status: 'unresolved', reason: 'unknown_mapping' });
});

test('propaga falha operacional da consulta', async () => {
  const error = new Error('fixture: falha de banco');
  await assert.rejects(resolvePassage(first, a, 'fixture:canon', {
    ...fixture, async referenceExists() { throw error; },
  }), error);
});
