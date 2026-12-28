import type {
  Answer,
  Chunk,
  ChunkDraft,
  ChunkingMode,
  EMBEDDING_DIMENSION,
  RawSynthesisOutput,
  SearchHit,
  SearchMode,
  TokenUsage,
  TranscriptDocument,
  UsfmBookId,
} from '../../domain/contracts';

/** Lê gravações locais (manifest.json + .vtt) e produz segmentos temporizados verificados. */
export interface TranscriptSource {
  loadFromExtractionFolder(folderPath: string): Promise<TranscriptDocument>;
}

export interface ChunkingOptions {
  readonly mode: ChunkingMode;
  readonly targetMinTokens?: number;
  readonly targetMaxTokens?: number;
  readonly overlapMinTokens?: number;
  readonly overlapMaxTokens?: number;
  readonly hardTokenCeiling?: number;
  readonly indexVersion: string;
}

/** Separa subtópicos via LLM (ou modo determinístico de baseline) e aplica união/overlap/teto. */
export interface ChunkingService {
  buildChunks(
    document: TranscriptDocument,
    options: ChunkingOptions,
  ): Promise<readonly ChunkDraft[]>;
}

/** Provedor local de embeddings de dimensão fixa (768D no MVP). */
export interface EmbeddingProvider {
  readonly modelId: string;
  readonly dimension: typeof EMBEDDING_DIMENSION;
  readonly maxTokens: number;
  embedDocuments(
    chunks: readonly Pick<ChunkDraft, 'video_title' | 'topic' | 'text_embedding'>[],
  ): Promise<readonly (readonly number[])[]>;
  embedQuery(query: string): Promise<readonly number[]>;
}

export interface SearchFilters {
  readonly video_ids?: readonly string[];
  readonly preacher_names?: readonly string[];
  readonly book_id?: UsfmBookId;
  readonly chapter?: number;
}

export interface SearchQuery {
  readonly text: string;
  readonly queryEmbedding?: readonly number[];
  readonly mode: SearchMode;
  readonly topK: number;
  readonly candidatePoolSize?: number;
  readonly filters?: SearchFilters;
}

/** Repositório híbrido local (LanceDB: vetores 768D + FTS/BM25 + RRF). */
export interface SearchRepository {
  readonly indexVersion: string;
  getVideoSourceHash(videoId: string): Promise<string | null>;
  upsertVideoChunks(videoId: string, chunks: readonly Chunk[]): Promise<void>;
  removeVideo(videoId: string): Promise<void>;
  search(query: SearchQuery): Promise<readonly SearchHit[]>;
  getChunksByIds(chunkIds: readonly string[]): Promise<readonly SearchHit[]>;
}

export interface SynthesisEvidence {
  readonly chunk_id: string;
  readonly video_id: string;
  readonly video_title: string;
  readonly preacher_name: string;
  readonly start_sec: number;
  readonly end_sec: number;
  readonly text_original: string;
}

export interface SynthesisRequest {
  readonly question: string;
  readonly evidence: readonly SynthesisEvidence[];
  readonly correctionFeedback?: string;
}

export interface RawSynthesisResult {
  readonly output: RawSynthesisOutput;
  readonly usage?: TokenUsage;
  readonly duration_ms: number;
}

/** Provedor de síntese estruturada (`antigravity` no MVP; preparado para `codex` futuro). */
export interface SynthesisProvider {
  readonly providerId: 'antigravity' | 'codex';
  synthesize(request: SynthesisRequest): Promise<RawSynthesisResult>;
}

export type CitationValidationResult =
  | { readonly ok: true; readonly answer: Answer }
  | { readonly ok: false; readonly errors: readonly string[] };

/** Validador determinístico pós-LLM que resolve timestamps e metadados direto do banco. */
export interface CitationValidator {
  validate(
    raw: RawSynthesisOutput,
    allowedHits: readonly SearchHit[],
  ): CitationValidationResult;
}

export type EvaluationScenario =
  | 'A_bm25'
  | 'B_vector_768d'
  | 'C_hybrid_rrf'
  | 'D_hybrid_no_context'
  | 'D_hybrid_with_context';

export interface ExpectedSpan {
  readonly video_id: string;
  readonly start_sec: number;
  readonly end_sec: number;
}

export interface EvaluationQuestion {
  readonly id: string;
  readonly question: string;
  readonly category:
    | 'literal'
    | 'paraphrase'
    | 'implicit_theme'
    | 'bible_reference'
    | 'caption_noise'
    | 'unanswerable';
  readonly expected_spans: readonly ExpectedSpan[];
  readonly should_refuse: boolean;
}

export interface EvaluationMetrics {
  readonly recall_at_5: number;
  readonly recall_at_10: number;
  readonly mrr_at_10: number;
  readonly citation_precision: number;
  readonly refusal_accuracy: number;
  readonly latency_p50_ms: number;
  readonly latency_p95_ms: number;
  readonly avg_query_tokens: number;
  readonly peak_ram_mb: number;
}

export interface EvaluationReport {
  readonly scenario: EvaluationScenario;
  readonly index_version: string;
  readonly embedding_model: string;
  readonly question_count: number;
  readonly metrics: EvaluationMetrics;
  readonly generated_at: string;
}

/** Executor de benchmarks comparativos repetíveis (cenários A–D). */
export interface EvaluationRunner {
  evaluate(
    questions: readonly EvaluationQuestion[],
    scenario: EvaluationScenario,
  ): Promise<EvaluationReport>;
}
