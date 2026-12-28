import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { readFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { test } from 'node:test';
import {
  EMBEDDING_DIMENSION,
  REFUSAL_MESSAGE,
  USFM_BOOK_IDS,
  isUsfmBookId,
  parseSegmentNumber,
  validateAnswer,
  validateBibleReference,
  validateChunk,
  validateCitation,
  validateSearchHit,
  validateTranscriptSegment,
} from '../src/features/sermon-search/domain/contracts.ts';

const rootDir = resolve(import.meta.dirname, '..');
const canonProfiles = JSON.parse(
  readFileSync(resolve(rootDir, 'content/packages/blivre/canon-profiles.json'), 'utf8'),
);
const golden = JSON.parse(
  readFileSync(resolve(rootDir, 'tests/fixtures/sermon-rag/contracts_golden.json'), 'utf8'),
);

test('alinha USFM_BOOK_IDS com todos os livros dos perfis da BLIVRE', () => {
  const blivreBooks = new Set();
  for (const profile of canonProfiles) {
    for (const book of profile.books) {
      blivreBooks.add(book.book_id);
      assert.equal(isUsfmBookId(book.book_id), true, `Código ausente: ${book.book_id}`);
    }
  }
  assert.equal(USFM_BOOK_IDS.length, blivreBooks.size);
  assert.deepEqual(new Set(USFM_BOOK_IDS), blivreBooks);
  assert.equal(isUsfmBookId('XYZ'), false);
});

test('confere integridade da fixture temporizada (.vtt + manifest.json + gabarito)', () => {
  const manifest = JSON.parse(
    readFileSync(resolve(rootDir, golden.manifest_relpath), 'utf8'),
  );
  const vttBytes = readFileSync(resolve(rootDir, golden.vtt_relpath));
  const vttHash = createHash('sha256').update(vttBytes).digest('hex');

  assert.equal(vttHash, golden.source_hash);
  assert.equal(manifest.source.id, golden.video_id);
  assert.equal(manifest.source.title, golden.video_title);
  assert.equal(manifest.source.channel, golden.preacher_name);
  assert.equal(manifest.files[0].sha256, vttHash);
  assert.equal(manifest.files[0].kind, 'transcript');
});

test('aceita contratos válidos de segmentos, chunks 768D, hits, citações e respostas', () => {
  assert.equal(parseSegmentNumber('s1'), 1);
  assert.equal(parseSegmentNumber('s42'), 42);
  assert.equal(parseSegmentNumber('s0'), null);
  assert.equal(parseSegmentNumber('1'), null);

  for (const segment of golden.segments) {
    assert.equal(validateTranscriptSegment(segment), true);
  }
  for (const chunk of golden.chunks) {
    assert.equal(chunk.embedding.length, EMBEDDING_DIMENSION);
    assert.equal(validateChunk(chunk), true);
    for (const ref of chunk.bible_references) {
      assert.equal(validateBibleReference(ref), true);
    }
  }
  for (const hit of golden.search_hits) {
    assert.equal(validateSearchHit(hit), true);
  }
  for (const citation of golden.answers.answered.citations) {
    assert.equal(validateCitation(citation), true);
  }
  assert.equal(validateAnswer(golden.answers.answered), true);
  assert.equal(validateAnswer(golden.answers.refused), true);
  assert.equal(golden.answers.refused.answer, REFUSAL_MESSAGE);
});

test('rejeita violações temporais, lacunas de segmentos, USFM inválido, dimensão != 768 e citações ausentes', () => {
  const inv = golden.invalid_samples;
  assert.equal(validateTranscriptSegment(inv.segment_inverted_time), false);
  assert.equal(validateBibleReference(inv.reference_invalid_usfm), false);
  assert.equal(
    validateBibleReference({
      book_id: 'LUK',
      chapter: 15,
      verse_start: 20,
      verse_end: 17,
      label: 'Lucas 15:20-17',
      mention_type: 'explicit',
    }),
    false,
  );
  assert.equal(validateChunk(inv.chunk_gap_segments), false);
  assert.equal(validateChunk(inv.chunk_wrong_dim), false);
  assert.equal(
    validateChunk({
      ...golden.chunks[0],
      embedding: [Number.NaN, ...golden.chunks[0].embedding.slice(1)],
    }),
    false,
  );
  assert.equal(validateAnswer(inv.answer_without_citation), false);
  assert.equal(validateAnswer(inv.refusal_wrong_message), false);
});
