import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { readFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { test } from 'node:test';
import {
  EMBEDDING_DIMENSION,
  REFUSAL_MESSAGE,
  USFM_BOOK_IDS,
  formatSpanClock,
  formatSpanRange,
  isUsfmBookId,
  parseSegmentNumber,
  validateAnswer,
  validateBibleReference,
  validateChunk,
  validateCitation,
  validateRagBridgeEvent,
  validateRagIndexState,
  validateSearchHit,
  validateSearchLatency,
  validateTokenUsage,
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

  const validUsage = {
    input_tokens: 1420,
    output_tokens: 185,
    thinking_tokens: 0,
    cache_read_tokens: 0,
    total_tokens: 1605,
  };
  const validLatency = {
    embedding_ms: 148.8,
    search_ms: 20.3,
    synthesis_ms: 4120.5,
    total_ms: 4289.6,
  };
  assert.equal(validateTokenUsage(validUsage), true);
  assert.equal(validateSearchLatency(validLatency), true);
  assert.equal(
    validateAnswer({
      ...golden.answers.answered,
      usage: validUsage,
      latency_ms: validLatency,
    }),
    true,
  );
  assert.equal(
    validateAnswer({
      ...golden.answers.answered,
      usage: { ...validUsage, total_tokens: -1 },
    }),
    false,
  );
  assert.equal(
    validateAnswer({
      ...golden.answers.refused,
      latency_ms: { ...validLatency, synthesis_ms: Number.NaN },
    }),
    false,
  );
});

test('valida protocolo de eventos IPC da bridge desktop e formatação de intervalos', () => {
  assert.equal(formatSpanClock(2.4), '00:02');
  assert.equal(formatSpanClock(125.9), '02:05');
  assert.equal(formatSpanClock(3661), '1:01:01');
  assert.equal(formatSpanRange(2, 24), '00:02 – 00:24');

  const validState = {
    index_version: 'v1',
    embedding_model: 'google/embeddinggemma-300m',
    total_videos: 1,
    total_chunks: 3,
    last_folder: '/tmp/extractions',
    videos: [
      {
        video_id: golden.video_id,
        video_title: golden.video_title,
        preacher_name: golden.preacher_name,
        language: 'pt-BR',
        chunk_count: 3,
        indexed_at: '2026-12-29T20:00:00Z',
        folder_available: true,
      },
    ],
  };

  assert.equal(validateRagIndexState(validState), true);
  assert.equal(validateRagIndexState({ ...validState, total_videos: 2 }), false);
  assert.equal(validateRagBridgeEvent({ event: 'ready', value: validState }), true);
  assert.equal(
    validateRagBridgeEvent({
      event: 'index_progress',
      value: {
        current: 1,
        total: 2,
        percent: 50,
        video_title: golden.video_title,
        stage: 'Gerando vetores 768D…',
      },
    }),
    true,
  );
  assert.equal(
    validateRagBridgeEvent({
      event: 'index_progress',
      value: { current: 3, total: 2, percent: 150, video_title: '', stage: '' },
    }),
    false,
  );
  assert.equal(
    validateRagBridgeEvent({
      event: 'index_complete',
      value: {
        indexed: 1,
        skipped: 0,
        total_discovered: 1,
        chunks_indexed: 3,
        state: validState,
      },
    }),
    true,
  );
  assert.equal(
    validateRagBridgeEvent({
      event: 'search_complete',
      value: {
        query: 'Lucas 15',
        mode: 'hybrid_rrf',
        hits: golden.search_hits,
        latency_ms: {
          embedding_ms: 45.2,
          search_ms: 8.1,
          synthesis_ms: 0,
          total_ms: 53.3,
        },
      },
    }),
    true,
  );
  assert.equal(
    validateRagBridgeEvent({
      event: 'ask_complete',
      value: {
        question: 'O que significa cair em si?',
        mode: 'hybrid_rrf',
        answer: golden.answers.answered,
        hits: golden.search_hits,
      },
    }),
    true,
  );
  assert.equal(
    validateRagBridgeEvent({
      event: 'ask_complete',
      value: {
        question: 'Pergunta sem evidência',
        mode: 'hybrid_rrf',
        answer: golden.answers.refused,
        hits: [],
      },
    }),
    true,
  );
  assert.equal(
    validateRagBridgeEvent({
      event: 'ask_complete',
      value: {
        question: 'Inválida sem citação',
        mode: 'hybrid_rrf',
        answer: golden.invalid_samples.answer_without_citation,
        hits: golden.search_hits,
      },
    }),
    false,
  );
  assert.equal(validateRagBridgeEvent({ event: 'unknown_event', value: {} }), false);
});
