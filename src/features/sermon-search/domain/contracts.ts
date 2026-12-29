export const EMBEDDING_DIMENSION = 768 as const;
export const DEFAULT_EMBEDDING_MODEL = 'google/embeddinggemma-300m' as const;
export const BASELINE_EMBEDDING_MODEL = 'intfloat/multilingual-e5-base' as const;
export const REFUSAL_MESSAGE =
  'Não encontrei informação suficiente no acervo para responder com segurança.' as const;

/**
 * Códigos USFM de 3 letras suportados pelos perfis protestante e católico
 * do pacote BLIVRE (`content/packages/blivre/canon-profiles.json`).
 */
export const USFM_BOOK_IDS = [
  'GEN', 'EXO', 'LEV', 'NUM', 'DEU', 'JOS', 'JDG', 'RUT', '1SA', '2SA',
  '1KI', '2KI', '1CH', '2CH', 'EZR', 'NEH', 'TOB', 'JDT', 'EST', '1MA',
  '2MA', 'JOB', 'PSA', 'PRO', 'ECC', 'SNG', 'WIS', 'SIR', 'ISA', 'JER',
  'LAM', 'BAR', 'EZK', 'DAN', 'HOS', 'JOL', 'AMO', 'OBA', 'JON', 'MIC',
  'NAM', 'HAB', 'ZEP', 'HAG', 'ZEC', 'MAL', 'MAT', 'MRK', 'LUK', 'JHN',
  'ACT', 'ROM', '1CO', '2CO', 'GAL', 'EPH', 'PHP', 'COL', '1TH', '2TH',
  '1TI', '2TI', 'TIT', 'PHM', 'HEB', 'JAS', '1PE', '2PE', '1JN', '2JN',
  '3JN', 'JUD', 'REV',
] as const;

export type UsfmBookId = (typeof USFM_BOOK_IDS)[number];
export type BibleMentionType = 'explicit' | 'thematic';
export type SearchMode = 'hybrid_rrf' | 'lexical_bm25' | 'vector';
export type ChunkingMode = 'llm_contextual' | 'deterministic_baseline';
export type RefusalReason =
  | 'no_hits'
  | 'model_insufficient_evidence'
  | 'invalid_citations_after_retry'
  | 'synthesis_validation_failed';

export interface TranscriptSegment {
  readonly segment_id: string;
  readonly video_id: string;
  readonly index: number;
  readonly start_sec: number;
  readonly end_sec: number;
  readonly text_original: string;
  readonly text_clean: string;
  readonly language: string | null;
  readonly source_cue_indices: readonly number[];
}

export interface TranscriptDocument {
  readonly video_id: string;
  readonly video_title: string;
  readonly preacher_name: string;
  readonly language: string;
  readonly source_hash: string;
  readonly manifest_path: string;
  readonly vtt_path: string;
  readonly segments: readonly TranscriptSegment[];
}

export interface BibleReference {
  readonly book_id: UsfmBookId;
  readonly chapter: number;
  readonly verse_start: number | null;
  readonly verse_end: number | null;
  readonly label: string;
  readonly mention_type: BibleMentionType;
}

export interface LlmChunkBoundary {
  readonly segment_start_id: string;
  readonly segment_end_id: string;
  readonly topic: string;
  readonly context_description: string;
  readonly bible_references: readonly BibleReference[];
  readonly boundary_reason?: string;
}

export interface ChunkDraft {
  readonly video_id: string;
  readonly video_title: string;
  readonly preacher_name: string;
  readonly chunk_id: string;
  readonly segment_ids: readonly string[];
  readonly start_sec: number;
  readonly end_sec: number;
  readonly language: string;
  readonly topic: string;
  readonly bible_references: readonly BibleReference[];
  readonly text_original: string;
  readonly text_clean: string;
  readonly context_description: string;
  readonly text_search: string;
  readonly text_embedding: string;
  readonly source_hash: string;
  readonly index_version: string;
  readonly created_at: string;
}

export interface Chunk extends ChunkDraft {
  readonly embedding: readonly number[];
  readonly embedding_model: string;
  readonly embedding_dim: typeof EMBEDDING_DIMENSION;
}

export interface SearchHit {
  readonly chunk_id: string;
  readonly video_id: string;
  readonly video_title: string;
  readonly preacher_name: string;
  readonly segment_ids: readonly string[];
  readonly start_sec: number;
  readonly end_sec: number;
  readonly language: string;
  readonly topic: string;
  readonly bible_references: readonly BibleReference[];
  readonly text_original: string;
  readonly score: number;
  readonly lexical_rank: number | null;
  readonly vector_rank: number | null;
  readonly lexical_score: number | null;
  readonly vector_score: number | null;
}

export interface RawLlmCitation {
  readonly chunk_id: string;
  readonly video_id: string;
}

export interface RawSynthesisOutput {
  readonly status: 'answered' | 'insufficient_evidence';
  readonly answer: string;
  readonly citations: readonly RawLlmCitation[];
}

export interface Citation {
  readonly chunk_id: string;
  readonly video_id: string;
  readonly video_title: string;
  readonly preacher_name: string;
  readonly start_sec: number;
  readonly end_sec: number;
  readonly text_original: string;
}

export interface TokenUsage {
  readonly input_tokens: number;
  readonly output_tokens: number;
  readonly thinking_tokens: number;
  readonly cache_read_tokens: number;
  readonly total_tokens: number;
}

export interface SearchLatency {
  readonly embedding_ms: number;
  readonly search_ms: number;
  readonly synthesis_ms: number;
  readonly total_ms: number;
}

export type Answer =
  | {
      readonly status: 'answered';
      readonly answer: string;
      readonly citations: readonly Citation[];
      readonly refusal_reason: null;
      readonly usage?: TokenUsage;
      readonly latency_ms?: SearchLatency;
    }
  | {
      readonly status: 'insufficient_evidence';
      readonly answer: typeof REFUSAL_MESSAGE;
      readonly citations: readonly [];
      readonly refusal_reason: RefusalReason;
      readonly usage?: TokenUsage;
      readonly latency_ms?: SearchLatency;
    };

export interface IndexedVideoSummary {
  readonly video_id: string;
  readonly video_title: string;
  readonly preacher_name: string;
  readonly language: string;
  readonly chunk_count: number;
  readonly indexed_at: string;
  readonly folder_available: boolean;
}

export interface RagIndexState {
  readonly index_version: string;
  readonly embedding_model: string;
  readonly total_videos: number;
  readonly total_chunks: number;
  readonly last_folder: string;
  readonly videos: readonly IndexedVideoSummary[];
}

export interface RagIndexProgress {
  readonly current: number;
  readonly total: number;
  readonly percent: number;
  readonly video_title: string;
  readonly stage: string;
}

export interface RagIndexComplete {
  readonly indexed: number;
  readonly skipped: number;
  readonly total_discovered: number;
  readonly chunks_indexed: number;
  readonly state: RagIndexState;
}

export interface RagVideoRemoved {
  readonly video_id: string;
  readonly state: RagIndexState;
}

export interface RagSearchComplete {
  readonly query: string;
  readonly mode: SearchMode;
  readonly hits: readonly SearchHit[];
  readonly latency_ms: SearchLatency;
}

export interface RagAskComplete {
  readonly question: string;
  readonly mode: SearchMode;
  readonly answer: Answer;
  readonly hits: readonly SearchHit[];
}

export type RagBridgeEvent =
  | { readonly event: 'ready'; readonly value: RagIndexState }
  | { readonly event: 'state'; readonly value: RagIndexState }
  | { readonly event: 'index_progress'; readonly value: RagIndexProgress }
  | { readonly event: 'index_complete'; readonly value: RagIndexComplete }
  | { readonly event: 'video_removed'; readonly value: RagVideoRemoved }
  | { readonly event: 'search_status'; readonly value: string }
  | { readonly event: 'search_complete'; readonly value: RagSearchComplete }
  | { readonly event: 'ask_complete'; readonly value: RagAskComplete }
  | { readonly event: 'cancelled'; readonly value: string }
  | { readonly event: 'error'; readonly value: string }
  | { readonly event: 'closed'; readonly value: string };

export interface RagQueryFilterInput {
  readonly video_ids?: readonly string[];
  readonly preacher_names?: readonly string[];
  readonly book_id?: UsfmBookId;
  readonly chapter?: number;
}

export type RagBridgeRequest =
  | { readonly action: 'status' }
  | { readonly action: 'cancel' }
  | {
      readonly action: 'index';
      readonly folder: string;
      readonly mode: ChunkingMode;
      readonly force?: boolean;
    }
  | { readonly action: 'remove_video'; readonly video_id: string }
  | {
      readonly action: 'search';
      readonly query: string;
      readonly mode: SearchMode;
      readonly top_k?: number;
      readonly filters?: RagQueryFilterInput;
    }
  | {
      readonly action: 'ask';
      readonly question: string;
      readonly mode: SearchMode;
      readonly top_k?: number;
      readonly filters?: RagQueryFilterInput;
    };

const USFM_SET: ReadonlySet<string> = new Set<string>(USFM_BOOK_IDS);
const SEGMENT_ID_PATTERN = /^s([1-9]\d*)$/;
const SHA256_PATTERN = /^[0-9a-f]{64}$/;

function isObject(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null && !Array.isArray(value);
}

function isNonEmptyText(value: unknown): value is string {
  return typeof value === 'string' && value.trim().length > 0;
}

function isPositiveInt(value: unknown): value is number {
  return typeof value === 'number' && Number.isSafeInteger(value) && value >= 1;
}

function isValidTimeSpan(startSec: unknown, endSec: unknown): boolean {
  return (
    typeof startSec === 'number' &&
    typeof endSec === 'number' &&
    Number.isFinite(startSec) &&
    Number.isFinite(endSec) &&
    startSec >= 0 &&
    endSec > startSec
  );
}

export function isUsfmBookId(value: unknown): value is UsfmBookId {
  return typeof value === 'string' && USFM_SET.has(value);
}

export function parseSegmentNumber(segmentId: string): number | null {
  const match = SEGMENT_ID_PATTERN.exec(segmentId);
  if (!match || !match[1]) return null;
  const parsed = Number(match[1]);
  return Number.isSafeInteger(parsed) && parsed >= 1 ? parsed : null;
}

export function validateTranscriptSegment(value: unknown): value is TranscriptSegment {
  if (!isObject(value)) return false;
  if (!isNonEmptyText(value.segment_id) || !isNonEmptyText(value.video_id)) return false;
  if (!isPositiveInt(value.index)) return false;
  const segNum = parseSegmentNumber(value.segment_id);
  if (segNum === null || segNum !== value.index) return false;
  if (!isValidTimeSpan(value.start_sec, value.end_sec)) return false;
  if (!isNonEmptyText(value.text_original) || !isNonEmptyText(value.text_clean)) return false;
  if (value.language !== null && !isNonEmptyText(value.language)) return false;
  if (!Array.isArray(value.source_cue_indices) || value.source_cue_indices.length === 0) return false;
  let previous = 0;
  for (const cueIndex of value.source_cue_indices) {
    if (!isPositiveInt(cueIndex) || cueIndex <= previous) return false;
    previous = cueIndex;
  }
  return true;
}

export function validateBibleReference(value: unknown): value is BibleReference {
  if (!isObject(value)) return false;
  if (!isUsfmBookId(value.book_id)) return false;
  if (!isPositiveInt(value.chapter)) return false;
  if (!isNonEmptyText(value.label)) return false;
  if (value.mention_type !== 'explicit' && value.mention_type !== 'thematic') return false;
  if (value.verse_start === null && value.verse_end === null) return true;
  if (!isPositiveInt(value.verse_start) || !isPositiveInt(value.verse_end)) return false;
  return value.verse_end >= value.verse_start;
}

function validateContiguousSegmentIds(segmentIds: unknown): segmentIds is readonly string[] {
  if (!Array.isArray(segmentIds) || segmentIds.length === 0) return false;
  let expected: number | null = null;
  for (const id of segmentIds) {
    if (typeof id !== 'string') return false;
    const current = parseSegmentNumber(id);
    if (current === null) return false;
    if (expected !== null && current !== expected) return false;
    expected = current + 1;
  }
  return true;
}

export function validateChunkDraft(value: unknown): value is ChunkDraft {
  if (!isObject(value)) return false;
  if (
    !isNonEmptyText(value.video_id) ||
    !isNonEmptyText(value.video_title) ||
    !isNonEmptyText(value.preacher_name) ||
    !isNonEmptyText(value.chunk_id) ||
    !isNonEmptyText(value.language) ||
    !isNonEmptyText(value.topic) ||
    !isNonEmptyText(value.text_original) ||
    !isNonEmptyText(value.text_clean) ||
    !isNonEmptyText(value.text_search) ||
    !isNonEmptyText(value.text_embedding) ||
    !isNonEmptyText(value.index_version) ||
    !isNonEmptyText(value.created_at)
  ) {
    return false;
  }
  if (typeof value.context_description !== 'string') return false;
  if (typeof value.source_hash !== 'string' || !SHA256_PATTERN.test(value.source_hash)) return false;
  if (!validateContiguousSegmentIds(value.segment_ids)) return false;
  if (!isValidTimeSpan(value.start_sec, value.end_sec)) return false;
  if (!Array.isArray(value.bible_references)) return false;
  return value.bible_references.every(validateBibleReference);
}

export function validateChunk(value: unknown): value is Chunk {
  if (!validateChunkDraft(value)) return false;
  const candidate = value as unknown as Record<string, unknown>;
  if (!isNonEmptyText(candidate.embedding_model)) return false;
  if (candidate.embedding_dim !== EMBEDDING_DIMENSION) return false;
  if (!Array.isArray(candidate.embedding) || candidate.embedding.length !== EMBEDDING_DIMENSION) {
    return false;
  }
  return candidate.embedding.every(
    (coord) => typeof coord === 'number' && Number.isFinite(coord),
  );
}

function isNullablePositiveInt(value: unknown): value is number | null {
  return value === null || isPositiveInt(value);
}

function isNullableFiniteNumber(value: unknown): value is number | null {
  return value === null || (typeof value === 'number' && Number.isFinite(value));
}

export function validateSearchHit(value: unknown): value is SearchHit {
  if (!isObject(value)) return false;
  if (
    !isNonEmptyText(value.chunk_id) ||
    !isNonEmptyText(value.video_id) ||
    !isNonEmptyText(value.video_title) ||
    !isNonEmptyText(value.preacher_name) ||
    !isNonEmptyText(value.language) ||
    !isNonEmptyText(value.topic) ||
    !isNonEmptyText(value.text_original)
  ) {
    return false;
  }
  if (!validateContiguousSegmentIds(value.segment_ids)) return false;
  if (!isValidTimeSpan(value.start_sec, value.end_sec)) return false;
  if (typeof value.score !== 'number' || !Number.isFinite(value.score) || value.score < 0) {
    return false;
  }
  if (!isNullablePositiveInt(value.lexical_rank) || !isNullablePositiveInt(value.vector_rank)) {
    return false;
  }
  if (value.lexical_rank === null && value.vector_rank === null) return false;
  if (!isNullableFiniteNumber(value.lexical_score) || !isNullableFiniteNumber(value.vector_score)) {
    return false;
  }
  if (!Array.isArray(value.bible_references)) return false;
  return value.bible_references.every(validateBibleReference);
}

function isNonNegativeInt(value: unknown): value is number {
  return typeof value === 'number' && Number.isSafeInteger(value) && value >= 0;
}

function isNonNegativeFiniteNumber(value: unknown): value is number {
  return typeof value === 'number' && Number.isFinite(value) && value >= 0;
}

export function validateTokenUsage(value: unknown): value is TokenUsage {
  if (!isObject(value)) return false;
  return (
    isNonNegativeInt(value.input_tokens) &&
    isNonNegativeInt(value.output_tokens) &&
    isNonNegativeInt(value.thinking_tokens) &&
    isNonNegativeInt(value.cache_read_tokens) &&
    isNonNegativeInt(value.total_tokens)
  );
}

export function validateSearchLatency(value: unknown): value is SearchLatency {
  if (!isObject(value)) return false;
  return (
    isNonNegativeFiniteNumber(value.embedding_ms) &&
    isNonNegativeFiniteNumber(value.search_ms) &&
    isNonNegativeFiniteNumber(value.synthesis_ms) &&
    isNonNegativeFiniteNumber(value.total_ms)
  );
}

export function validateCitation(value: unknown): value is Citation {
  if (!isObject(value)) return false;
  return (
    isNonEmptyText(value.chunk_id) &&
    isNonEmptyText(value.video_id) &&
    isNonEmptyText(value.video_title) &&
    isNonEmptyText(value.preacher_name) &&
    isNonEmptyText(value.text_original) &&
    isValidTimeSpan(value.start_sec, value.end_sec)
  );
}

const REFUSAL_REASONS: ReadonlySet<string> = new Set<RefusalReason>([
  'no_hits',
  'model_insufficient_evidence',
  'invalid_citations_after_retry',
  'synthesis_validation_failed',
]);

export function validateAnswer(value: unknown): value is Answer {
  if (!isObject(value)) return false;
  if (value.usage !== undefined && !validateTokenUsage(value.usage)) return false;
  if (value.latency_ms !== undefined && !validateSearchLatency(value.latency_ms)) return false;
  if (value.status === 'answered') {
    if (!isNonEmptyText(value.answer)) return false;
    if (value.refusal_reason !== null) return false;
    if (!Array.isArray(value.citations) || value.citations.length === 0) return false;
    return value.citations.every(validateCitation);
  }
  if (value.status === 'insufficient_evidence') {
    if (value.answer !== REFUSAL_MESSAGE) return false;
    if (!Array.isArray(value.citations) || value.citations.length !== 0) return false;
    return typeof value.refusal_reason === 'string' && REFUSAL_REASONS.has(value.refusal_reason);
  }
  return false;
}

const SEARCH_MODES: ReadonlySet<string> = new Set<SearchMode>([
  'hybrid_rrf',
  'lexical_bm25',
  'vector',
]);

export function isSearchMode(value: unknown): value is SearchMode {
  return typeof value === 'string' && SEARCH_MODES.has(value);
}

export function validateIndexedVideoSummary(value: unknown): value is IndexedVideoSummary {
  if (!isObject(value)) return false;
  return (
    isNonEmptyText(value.video_id) &&
    isNonEmptyText(value.video_title) &&
    isNonEmptyText(value.preacher_name) &&
    isNonEmptyText(value.language) &&
    isNonNegativeInt(value.chunk_count) &&
    isNonEmptyText(value.indexed_at) &&
    typeof value.folder_available === 'boolean'
  );
}

export function validateRagIndexState(value: unknown): value is RagIndexState {
  if (!isObject(value)) return false;
  if (
    !isNonEmptyText(value.index_version) ||
    !isNonEmptyText(value.embedding_model) ||
    !isNonNegativeInt(value.total_videos) ||
    !isNonNegativeInt(value.total_chunks) ||
    typeof value.last_folder !== 'string' ||
    !Array.isArray(value.videos)
  ) {
    return false;
  }
  return (
    value.videos.length === value.total_videos &&
    value.videos.every(validateIndexedVideoSummary)
  );
}

export function validateRagBridgeEvent(value: unknown): value is RagBridgeEvent {
  if (!isObject(value) || typeof value.event !== 'string') return false;
  const payload = value.value;
  switch (value.event) {
    case 'ready':
    case 'state':
      return validateRagIndexState(payload);
    case 'index_progress':
      return (
        isObject(payload) &&
        isPositiveInt(payload.current) &&
        isPositiveInt(payload.total) &&
        payload.current <= payload.total &&
        typeof payload.percent === 'number' &&
        Number.isFinite(payload.percent) &&
        payload.percent >= 0 &&
        payload.percent <= 100 &&
        typeof payload.video_title === 'string' &&
        typeof payload.stage === 'string'
      );
    case 'index_complete':
      return (
        isObject(payload) &&
        isNonNegativeInt(payload.indexed) &&
        isNonNegativeInt(payload.skipped) &&
        isNonNegativeInt(payload.total_discovered) &&
        isNonNegativeInt(payload.chunks_indexed) &&
        validateRagIndexState(payload.state)
      );
    case 'video_removed':
      return (
        isObject(payload) &&
        isNonEmptyText(payload.video_id) &&
        validateRagIndexState(payload.state)
      );
    case 'search_status':
    case 'cancelled':
    case 'error':
    case 'closed':
      return typeof payload === 'string';
    case 'search_complete':
      return (
        isObject(payload) &&
        isNonEmptyText(payload.query) &&
        isSearchMode(payload.mode) &&
        Array.isArray(payload.hits) &&
        payload.hits.every(validateSearchHit) &&
        validateSearchLatency(payload.latency_ms)
      );
    case 'ask_complete':
      return (
        isObject(payload) &&
        isNonEmptyText(payload.question) &&
        isSearchMode(payload.mode) &&
        validateAnswer(payload.answer) &&
        Array.isArray(payload.hits) &&
        payload.hits.every(validateSearchHit)
      );
    default:
      return false;
  }
}

export function formatSpanClock(seconds: number): string {
  const clamped = Number.isFinite(seconds) && seconds > 0 ? Math.floor(seconds) : 0;
  const hrs = Math.floor(clamped / 3600);
  const mins = Math.floor((clamped % 3600) / 60);
  const secs = clamped % 60;
  const mm = String(mins).padStart(2, '0');
  const ss = String(secs).padStart(2, '0');
  return hrs > 0 ? `${hrs}:${mm}:${ss}` : `${mm}:${ss}`;
}

export function formatSpanRange(startSec: number, endSec: number): string {
  return `${formatSpanClock(startSec)} – ${formatSpanClock(endSec)}`;
}
