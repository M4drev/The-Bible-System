import assert from 'node:assert/strict';
import { test } from 'node:test';
import { matchesAddress } from '../src/features/materials/domain/material.ts';

const target = { book_id: 'SYN', start: { chapter: 2, verse: '3' }, end: { chapter: 2, verse: '5' } };
const address = (chapter, verse, book = 'SYN') => ({ book, chapter, verse });

test('destaca apenas endereços no intervalo descritivo consultado', () => {
  assert.equal(matchesAddress(target, address(2, '4')), true);
  assert.equal(matchesAddress(target, address(2, '6')), false);
  assert.equal(matchesAddress(target, address(1, '4')), false);
  assert.equal(matchesAddress(target, address(2, '4', 'OTHER')), false);
  const spanning = { ...target, end: { chapter: 4, verse: '2' } };
  assert.equal(matchesAddress(spanning, address(3, '200')), true);
  assert.equal(matchesAddress(spanning, address(4, '3')), false);
});

test('não reduz rótulos não numéricos a inteiros nem inventa ordenação entre eles', () => {
  const labelled = { ...target, start: { chapter: 2, verse: '3a' }, end: { chapter: 2, verse: '3a' } };
  assert.equal(matchesAddress(labelled, address(2, '3a')), true);
  for (const label of ['3', '3b', '3-4']) assert.equal(matchesAddress(labelled, address(2, label)), false);
  assert.equal(matchesAddress(target, address(2, '3a')), false);
});
