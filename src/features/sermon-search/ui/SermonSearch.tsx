import { useEffect, useId, useRef, useState } from 'react';
import type { SermonSearchClient, SermonSearchSession } from '../application/ports/SermonSearchClient';
import {
  formatSpanRange,
  type ChunkingMode,
  type RagAskComplete,
  type RagBridgeRequest,
  type RagIndexProgress,
  type RagIndexState,
  type RagSearchComplete,
  type RefusalReason,
  type SearchHit,
  type SearchMode,
} from '../domain/contracts';
import './SermonSearch.css';

export interface OpenCitedExcerptRequest {
  readonly videoId: string;
  readonly videoTitle: string;
  readonly startSec: number;
  readonly endSec: number;
}

type SessionPhase =
  | 'connecting'
  | 'idle'
  | 'indexing'
  | 'searching'
  | 'asking'
  | 'cancelling'
  | 'closed';

const EMPTY_INDEX_STATE: RagIndexState = {
  index_version: 'v1',
  embedding_model: 'google/embeddinggemma-300m',
  total_videos: 0,
  total_chunks: 0,
  last_folder: '',
  videos: [],
};

function errorMessage(error: unknown): string {
  return error instanceof Error ? error.message : String(error);
}

function describeRefusalReason(reason: RefusalReason): string {
  switch (reason) {
    case 'no_hits':
      return 'Nenhum trecho do índice local atingiu correspondência para esta pergunta.';
    case 'model_insufficient_evidence':
      return 'Os trechos originais recuperados não sustentam uma resposta factual segura.';
    case 'invalid_citations_after_retry':
      return 'A síntese foi recusada porque as citações geradas não passaram na validação determinística contra o banco.';
    case 'synthesis_validation_failed':
      return 'A síntese estruturada via agy não pôde ser validada com segurança.';
  }
}

function describeSearchMode(mode: SearchMode): string {
  switch (mode) {
    case 'hybrid_rrf':
      return 'Híbrida (BM25 + vetor 768D + RRF)';
    case 'lexical_bm25':
      return 'Léxica (BM25 pt-BR)';
    case 'vector':
      return 'Vetorial (768D)';
  }
}

export function SermonSearch({
  client,
  onOpenExcerpt,
}: {
  client: SermonSearchClient;
  onOpenExcerpt?: (excerpt: OpenCitedExcerptRequest) => void;
}) {
  const uid = useId();
  const sessionRef = useRef<SermonSearchSession | null>(null);

  const [phase, setPhase] = useState<SessionPhase>('connecting');
  const [activeOperation, setActiveOperation] = useState<'index' | 'query' | null>(null);
  const [indexState, setIndexState] = useState<RagIndexState>(EMPTY_INDEX_STATE);
  const [indexerExpanded, setIndexerExpanded] = useState(true);

  const [folder, setFolder] = useState('');
  const [chunkingMode, setChunkingMode] = useState<ChunkingMode>('llm_contextual');
  const [forceReindex, setForceReindex] = useState(false);
  const [indexProgress, setIndexProgress] = useState<RagIndexProgress | null>(null);

  const [queryText, setQueryText] = useState('');
  const [searchMode, setSearchMode] = useState<SearchMode>('hybrid_rrf');
  const [videoFilter, setVideoFilter] = useState('');

  const [statusMessage, setStatusMessage] = useState('Conectando ao índice local de pregações…');
  const [errorText, setErrorText] = useState('');
  const [askResult, setAskResult] = useState<RagAskComplete | null>(null);
  const [searchResult, setSearchResult] = useState<RagSearchComplete | null>(null);

  useEffect(() => {
    let disposed = false;
    const opened = client.open((event) => {
      if (disposed) return;
      switch (event.event) {
        case 'ready':
        case 'state': {
          setIndexState(event.value);
          if (event.event === 'ready') {
            if (event.value.last_folder) setFolder(event.value.last_folder);
            setIndexerExpanded(event.value.total_videos === 0);
            setPhase('idle');
            setStatusMessage(
              event.value.total_videos > 0
                ? `Índice pronto com ${event.value.total_videos} gravação(ões) e ${event.value.total_chunks} trechos.`
                : 'Índice vazio. Escolha uma pasta de gravações para indexar antes de pesquisar.',
            );
          }
          break;
        }
        case 'index_progress': {
          setIndexProgress(event.value);
          setStatusMessage(
            `${event.value.current}/${event.value.total} · ${event.value.video_title} — ${event.value.stage}`,
          );
          break;
        }
        case 'index_complete': {
          const v = event.value;
          setIndexState(v.state);
          setIndexProgress(null);
          setActiveOperation(null);
          setPhase('idle');
          setStatusMessage(
            `Indexação concluída: ${v.indexed} indexada(s), ${v.skipped} já atualizada(s) (${v.state.total_chunks} trechos disponíveis).`,
          );
          break;
        }
        case 'video_removed': {
          setIndexState(event.value.state);
          setVideoFilter((prev) => (prev === event.value.video_id ? '' : prev));
          setStatusMessage('Gravação removida do índice local.');
          break;
        }
        case 'search_status': {
          setStatusMessage(event.value);
          break;
        }
        case 'search_complete': {
          setSearchResult(event.value);
          setAskResult(null);
          setActiveOperation(null);
          setPhase('idle');
          setStatusMessage(
            `${event.value.hits.length} trecho(s) recuperado(s) em ${Math.round(event.value.latency_ms.total_ms)} ms.`,
          );
          break;
        }
        case 'ask_complete': {
          setAskResult(event.value);
          setSearchResult(null);
          setActiveOperation(null);
          setPhase('idle');
          setStatusMessage(
            event.value.answer.status === 'answered'
              ? `Resposta verificada com ${event.value.answer.citations.length} citação(ões) do banco.`
              : 'Consulta concluída sem evidência suficiente no acervo.',
          );
          break;
        }
        case 'cancelled': {
          setIndexProgress(null);
          setActiveOperation(null);
          setPhase('idle');
          setStatusMessage(event.value);
          break;
        }
        case 'error': {
          setErrorText(event.value);
          setIndexProgress(null);
          setActiveOperation(null);
          setPhase('idle');
          setStatusMessage('A operação não pôde ser concluída.');
          break;
        }
        case 'closed': {
          setIndexProgress(null);
          setActiveOperation(null);
          setPhase('closed');
          setStatusMessage(event.value);
          break;
        }
      }
    });

    void opened
      .then((session) => {
        if (disposed) void session.close();
        else sessionRef.current = session;
      })
      .catch((err) => {
        if (!disposed) {
          setPhase('closed');
          setErrorText(errorMessage(err));
        }
      });

    return () => {
      disposed = true;
      sessionRef.current = null;
      void opened.then((session) => session.close()).catch(() => {});
    };
  }, [client]);

  const isIdle = phase === 'idle';
  const isBusy = phase === 'indexing' || phase === 'searching' || phase === 'asking' || phase === 'cancelling';
  const hasIndexedVideos = indexState.total_videos > 0;
  const videoAvailability = new Map(
    indexState.videos.map((item) => [item.video_id, item.folder_available]),
  );

  async function sendRequest(
    request: RagBridgeRequest,
    nextPhase: SessionPhase,
    operation: 'index' | 'query' | null,
  ) {
    setErrorText('');
    setPhase(nextPhase);
    setActiveOperation(operation);
    try {
      if (!sessionRef.current) {
        throw new Error('Sessão de busca indisponível. Feche e reabra esta aba.');
      }
      await sessionRef.current.request(request);
    } catch (err) {
      setPhase('idle');
      setActiveOperation(null);
      setErrorText(errorMessage(err));
    }
  }

  async function handlePickFolder() {
    setErrorText('');
    try {
      const picked = await client.pickFolder();
      if (picked !== null) setFolder(picked);
    } catch (err) {
      setErrorText(errorMessage(err));
    }
  }

  function buildFilters() {
    return videoFilter ? { video_ids: [videoFilter] } : undefined;
  }

  function handleAskSubmit() {
    const trimmed = queryText.trim();
    if (!trimmed || !isIdle || !hasIndexedVideos) return;
    const filters = buildFilters();
    setIndexerExpanded(false);
    setStatusMessage('Iniciando busca e síntese verificada…');
    void sendRequest(
      {
        action: 'ask',
        question: trimmed,
        mode: searchMode,
        top_k: 6,
        ...(filters ? { filters } : {}),
      },
      'asking',
      'query',
    );
  }

  function handleSearchOnly() {
    const trimmed = queryText.trim();
    if (!trimmed || !isIdle || !hasIndexedVideos) return;
    const filters = buildFilters();
    setIndexerExpanded(false);
    setStatusMessage('Buscando trechos no índice local…');
    void sendRequest(
      {
        action: 'search',
        query: trimmed,
        mode: searchMode,
        top_k: 6,
        ...(filters ? { filters } : {}),
      },
      'searching',
      'query',
    );
  }

  function handleStartIndex() {
    const trimmed = folder.trim();
    if (!trimmed || !isIdle) return;
    setIndexProgress(null);
    setStatusMessage('Descobrindo transcrições locais para indexação…');
    void sendRequest(
      {
        action: 'index',
        folder: trimmed,
        mode: chunkingMode,
        force: forceReindex,
      },
      'indexing',
      'index',
    );
  }

  function handleCancel() {
    if (!isBusy || phase === 'cancelling') return;
    setStatusMessage('Cancelando operação…');
    void sendRequest({ action: 'cancel' }, 'cancelling', activeOperation);
  }

  async function handleRemoveVideo(videoId: string) {
    if (!isIdle || !sessionRef.current) return;
    setErrorText('');
    try {
      await sessionRef.current.request({ action: 'remove_video', video_id: videoId });
    } catch (err) {
      setErrorText(errorMessage(err));
    }
  }

  const displayedHits: readonly SearchHit[] = askResult
    ? askResult.hits
    : searchResult
      ? searchResult.hits
      : [];

  return (
    <section className="sermon-search" aria-label="Busca em pregações">
      <header className="sermon-search-header">
        <div>
          <span className="eyebrow">RAG local · LanceDB 768D + agy</span>
          <h1>Buscar em pregações</h1>
          <p>
            Pesquise por palavras, significado ou passagem bíblica nas transcrições locais e abra o
            trecho exato com citações verificadas no banco.
          </p>
        </div>
        <button
          type="button"
          aria-expanded={indexerExpanded}
          onClick={() => setIndexerExpanded((prev) => !prev)}
        >
          {indexerExpanded ? 'Recolher acervo' : 'Indexar gravações'}
        </button>
      </header>

      <div className="sermon-ledger" role="region" aria-label="Estado do índice local">
        <div className="sermon-ledger-cell">
          <span className="eyebrow">Gravações</span>
          <strong>{indexState.total_videos}</strong>
        </div>
        <div className="sermon-ledger-cell">
          <span className="eyebrow">Trechos 768D</span>
          <strong>{indexState.total_chunks}</strong>
        </div>
        <div className="sermon-ledger-cell">
          <span className="eyebrow">Índice · Modelo</span>
          <strong>
            {indexState.index_version} · {indexState.embedding_model.replace('google/', '')}
          </strong>
        </div>
      </div>

      {indexerExpanded && (
        <section className="sermon-indexer" aria-label="Acervo e indexação local">
          <div className="sermon-section-head">
            <span className="eyebrow">Ingestão sob demanda</span>
            <h2>Indexar gravações locais</h2>
            <p className="sermon-note">
              Aponte para a pasta de uma gravação (<code>youtube-…</code>) ou para a pasta de
              downloads inteira. Os vetores e o LanceDB ficam nesta máquina; a segmentação semântica
              e a síntese usam o <code>agy</code> autenticado.
            </p>
          </div>

          <form
            className="sermon-index-form"
            onSubmit={(e) => {
              e.preventDefault();
              handleStartIndex();
            }}
          >
            <fieldset disabled={!isIdle}>
              <legend className="visually-hidden">Opções de indexação</legend>
              <div className="sermon-field">
                <label htmlFor={uid + '-folder'}>Pasta da gravação ou de downloads</label>
                <div className="sermon-path-row">
                  <input
                    id={uid + '-folder'}
                    type="text"
                    required
                    value={folder}
                    onChange={(e) => setFolder(e.target.value)}
                    placeholder="/caminho/para/downloads ou youtube-…"
                  />
                  <button type="button" onClick={() => void handlePickFolder()}>
                    Escolher pasta…
                  </button>
                </div>
              </div>

              <div className="sermon-options-grid">
                <label htmlFor={uid + '-chunk-mode'}>
                  Segmentação de argumentos
                  <select
                    id={uid + '-chunk-mode'}
                    value={chunkingMode}
                    onChange={(e) => setChunkingMode(e.target.value as ChunkingMode)}
                  >
                    <option value="llm_contextual">
                      Semântica e contextual via agy (recomendada)
                    </option>
                    <option value="deterministic_baseline">
                      Determinística local (sem agy / offline)
                    </option>
                  </select>
                </label>

                <label className="sermon-checkbox">
                  <input
                    type="checkbox"
                    checked={forceReindex}
                    onChange={(e) => setForceReindex(e.target.checked)}
                  />
                  <span>Reindexar mesmo sem alteração no arquivo VTT</span>
                </label>
              </div>

              <div className="sermon-action-pair">
                <button type="submit" className="primary" disabled={!folder.trim()}>
                  Indexar pasta
                </button>
              </div>
            </fieldset>
          </form>

          {(phase === 'indexing' || (phase === 'cancelling' && activeOperation === 'index')) && (
            <div className="sermon-progress-box">
              <label>
                Progresso da indexação{' '}
                <progress max={100} value={indexProgress?.percent ?? 0} />{' '}
                <span>{indexProgress ? `${Math.round(indexProgress.percent)}%` : ''}</span>
              </label>
              <button
                type="button"
                disabled={phase === 'cancelling'}
                onClick={handleCancel}
              >
                {phase === 'cancelling' ? 'Cancelando…' : 'Cancelar indexação'}
              </button>
            </div>
          )}

          {indexState.videos.length > 0 && (
            <div className="sermon-indexed-list" aria-label="Gravações indexadas">
              <span className="eyebrow">
                Acervo disponível ({indexState.videos.length})
              </span>
              <ul>
                {indexState.videos.map((vid) => (
                  <li key={vid.video_id} className="sermon-indexed-row">
                    <div className="sermon-indexed-meta">
                      <strong>{vid.video_title}</strong>
                      <span>
                        {vid.preacher_name} · {vid.chunk_count} trecho(s) · {vid.language}
                        {!vid.folder_available && ' · Pasta local indisponível'}
                      </span>
                    </div>
                    <button
                      type="button"
                      className="text-button"
                      disabled={!isIdle}
                      aria-label={`Remover ${vid.video_title} do índice`}
                      onClick={() => void handleRemoveVideo(vid.video_id)}
                    >
                      Remover
                    </button>
                  </li>
                ))}
              </ul>
            </div>
          )}
        </section>
      )}

      <section className="sermon-query-section" aria-label="Consulta ao acervo">
        <form
          className="sermon-query-form"
          onSubmit={(e) => {
            e.preventDefault();
            handleAskSubmit();
          }}
        >
          <fieldset disabled={!isIdle || !hasIndexedVideos}>
            <legend className="visually-hidden">Pesquisar pregações</legend>
            <div className="sermon-field">
              <label htmlFor={uid + '-query'}>Pergunta ou termos de busca</label>
              <input
                id={uid + '-query'}
                data-testid="sermon-query-input"
                type="search"
                required
                disabled={!isIdle || !hasIndexedVideos}
                value={queryText}
                onChange={(e) => setQueryText(e.target.value)}
                placeholder={
                  hasIndexedVideos
                    ? 'Ex.: Segundo Lucas 15:17-20, o que significa cair em si?'
                    : 'Indexe ao menos uma gravação acima para habilitar a busca'
                }
              />
            </div>

            <div className="sermon-options-grid">
              <label htmlFor={uid + '-search-mode'}>
                Rota de recuperação
                <select
                  id={uid + '-search-mode'}
                  value={searchMode}
                  onChange={(e) => setSearchMode(e.target.value as SearchMode)}
                >
                  <option value="hybrid_rrf">Híbrida (BM25 + vetor 768D + RRF)</option>
                  <option value="lexical_bm25">Léxica (BM25 em português)</option>
                  <option value="vector">Semântica (similaridade vetorial 768D)</option>
                </select>
              </label>

              <label htmlFor={uid + '-video-filter'}>
                Escopo no acervo
                <select
                  id={uid + '-video-filter'}
                  value={videoFilter}
                  onChange={(e) => setVideoFilter(e.target.value)}
                >
                  <option value="">Todas as gravações ({indexState.total_videos})</option>
                  {indexState.videos.map((v) => (
                    <option key={v.video_id} value={v.video_id}>
                      {v.video_title} ({v.preacher_name})
                    </option>
                  ))}
                </select>
              </label>
            </div>

            <div className="sermon-action-pair">
              <button
                type="submit"
                className="primary"
                disabled={!queryText.trim()}
              >
                Perguntar com síntese
              </button>
              <button
                type="button"
                disabled={!queryText.trim()}
                onClick={handleSearchOnly}
              >
                Só buscar trechos
              </button>
            </div>
          </fieldset>
        </form>

        <div className="sermon-status-bar">
          <p role="status">{statusMessage}</p>
          {(phase === 'searching' ||
            phase === 'asking' ||
            (phase === 'cancelling' && activeOperation === 'query')) && (
            <button
              type="button"
              disabled={phase === 'cancelling'}
              onClick={handleCancel}
            >
              {phase === 'cancelling' ? 'Cancelando…' : 'Cancelar consulta'}
            </button>
          )}
        </div>
        {errorText && (
          <p role="alert" className="sermon-error">
            {errorText}
          </p>
        )}
      </section>

      {askResult && (
        <section className="sermon-answer-section" aria-label="Resposta da consulta">
          {askResult.answer.status === 'answered' ? (
            <article className="sermon-proof-sheet" data-testid="sermon-verified-answer">
              <header className="sermon-proof-header">
                <span className="eyebrow">
                  Resposta verificada · {askResult.answer.citations.length} citação(ões) ·{' '}
                  {describeSearchMode(askResult.mode)}
                </span>
                <h2>Síntese fundamentada no acervo</h2>
              </header>
              <p className="sermon-answer-body">{askResult.answer.answer}</p>
              {askResult.answer.latency_ms && (
                <p className="sermon-telemetry">
                  Tempo total: {Math.round(askResult.answer.latency_ms.total_ms)} ms (busca local:{' '}
                  {Math.round(
                    askResult.answer.latency_ms.embedding_ms +
                      askResult.answer.latency_ms.search_ms,
                  )}{' '}
                  ms · síntese: {Math.round(askResult.answer.latency_ms.synthesis_ms)} ms)
                </p>
              )}

              <div className="sermon-citations" aria-label="Citações verificadas">
                <span className="eyebrow">Evidências originais citadas</span>
                <div className="sermon-citation-matrix">
                  {askResult.answer.citations.map((cit, index) => {
                    const spanLabel = formatSpanRange(cit.start_sec, cit.end_sec);
                    const available = videoAvailability.get(cit.video_id) ?? true;
                    return (
                      <article
                        key={cit.chunk_id}
                        className={
                          'sermon-citation-cell' + (index === 0 ? ' is-highlighted' : '')
                        }
                        data-testid="sermon-citation-card"
                      >
                        <header className="sermon-citation-meta">
                          <div>
                            <h3>{cit.video_title}</h3>
                            <span className="sermon-preacher">{cit.preacher_name}</span>
                          </div>
                          <span className="sermon-timestamp">{spanLabel}</span>
                        </header>
                        <blockquote className="sermon-quote">{cit.text_original}</blockquote>
                        <footer className="sermon-citation-actions">
                          {onOpenExcerpt && (
                            <button
                              type="button"
                              className={index === 0 ? 'primary' : undefined}
                              title={
                                available
                                  ? `Abrir ${cit.video_title} em ${spanLabel}`
                                  : 'Pasta original movida ou indisponível'
                              }
                              onClick={() =>
                                onOpenExcerpt({
                                  videoId: cit.video_id,
                                  videoTitle: cit.video_title,
                                  startSec: cit.start_sec,
                                  endSec: cit.end_sec,
                                })
                              }
                            >
                              Abrir trecho · {spanLabel}
                            </button>
                          )}
                        </footer>
                      </article>
                    );
                  })}
                </div>
              </div>
            </article>
          ) : (
            <article
              className="sermon-refusal-sheet"
              data-testid="sermon-refusal-box"
              data-refusal-reason={askResult.answer.refusal_reason}
            >
              <span className="eyebrow">Recusa explícita · fidelidade preservada</span>
              <h2>Sem resposta afirmada</h2>
              <p className="sermon-refusal-message">{askResult.answer.answer}</p>
              <p className="sermon-note">
                {describeRefusalReason(askResult.answer.refusal_reason)}
              </p>
            </article>
          )}
        </section>
      )}

      {(searchResult || (askResult && askResult.hits.length > 0)) && (
        <section className="sermon-hits-section" aria-label="Trechos recuperados">
          {askResult ? (
            <details className="sermon-hits-details">
              <summary>
                Inspecionar trechos recuperados na busca ({displayedHits.length})
              </summary>
              <HitList
                hits={displayedHits}
                mode={askResult.mode}
                onOpenExcerpt={onOpenExcerpt}
              />
            </details>
          ) : (
            <>
              <div className="sermon-section-head">
                <span className="eyebrow">
                  Recuperação local · {describeSearchMode(searchResult!.mode)}
                </span>
                <h2>
                  {displayedHits.length > 0
                    ? `Trechos encontrados (${displayedHits.length})`
                    : 'Nenhum trecho correspondente'}
                </h2>
              </div>
              {displayedHits.length > 0 ? (
                <HitList
                  hits={displayedHits}
                  mode={searchResult!.mode}
                  onOpenExcerpt={onOpenExcerpt}
                />
              ) : (
                <p className="sermon-note">
                  Nenhum trecho correspondeu aos termos informados no índice local.
                </p>
              )}
            </>
          )}
        </section>
      )}
    </section>
  );
}

function HitList({
  hits,
  onOpenExcerpt,
}: {
  hits: readonly SearchHit[];
  mode: SearchMode;
  onOpenExcerpt: ((excerpt: OpenCitedExcerptRequest) => void) | undefined;
}) {
  return (
    <div className="sermon-hits-list">
      {hits.map((hit) => {
        const spanLabel = formatSpanRange(hit.start_sec, hit.end_sec);
        const rankBadges: string[] = [];
        if (hit.lexical_rank !== null) rankBadges.push(`BM25 #${hit.lexical_rank}`);
        if (hit.vector_rank !== null) rankBadges.push(`Vetor #${hit.vector_rank}`);
        return (
          <article key={hit.chunk_id} className="sermon-hit-cell" data-testid="sermon-hit-card">
            <header className="sermon-citation-meta">
              <div>
                <h3>{hit.topic || hit.video_title}</h3>
                <span className="sermon-preacher">
                  {hit.video_title} · {hit.preacher_name}
                  {rankBadges.length > 0 ? ` · ${rankBadges.join(' · ')}` : ''}
                </span>
              </div>
              <span className="sermon-timestamp">{spanLabel}</span>
            </header>
            {hit.bible_references.length > 0 && (
              <ul className="sermon-bible-refs" aria-label="Referências bíblicas identificadas">
                {hit.bible_references.map((ref) => (
                  <li key={`${ref.book_id}-${ref.chapter}-${ref.verse_start ?? 0}`}>
                    {ref.label}
                  </li>
                ))}
              </ul>
            )}
            <blockquote className="sermon-quote">{hit.text_original}</blockquote>
            {onOpenExcerpt && (
              <footer className="sermon-citation-actions">
                <button
                  type="button"
                  onClick={() =>
                    onOpenExcerpt({
                      videoId: hit.video_id,
                      videoTitle: hit.video_title,
                      startSec: hit.start_sec,
                      endSec: hit.end_sec,
                    })
                  }
                >
                  Abrir trecho · {spanLabel}
                </button>
              </footer>
            )}
          </article>
        );
      })}
    </div>
  );
}
