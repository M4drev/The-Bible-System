import { useEffect, useRef, useState } from 'react';
import type { MaterialRepository } from '../application/ports/MaterialRepository';
import type { Material, SearchHit, SearchPage } from '../domain/material';
import { emptySearch, timeLabel } from '../domain/material';

const reasons: Record<string, string> = {
  text: 'Encontrado na transcrição',
  metadata: 'Encontrado nos metadados',
  person: 'Professor associado',
  passage: 'Passagem relacionada · conferir correspondência',
};

type OpenContext = (hit: SearchHit, beside: boolean) => void;

export function ContextResults({ results, page, busy, insideMaterial, onPage, onOpen }: {
  results: SearchPage;
  page: number;
  busy: boolean;
  insideMaterial?: boolean;
  onPage(page: number): void;
  onOpen: OpenContext;
}) {
  if (!results.hits.length) return null;
  const Title = insideMaterial ? 'h3' : 'h2';
  return <>
    {results.hits.map(hit => <article className="material-card" key={hit.revision + hit.context.id}>
      {!insideMaterial && <p className="material-meta result-origin">{hit.material_title}</p>}
      <Title>{hit.context.title}</Title>
      <p className="result-reason">
        <span>{timeLabel(hit.start_ms)} — {timeLabel(hit.end_ms)}</span>
        {!insideMaterial && ` · ${reasons[hit.reason]}`}
      </p>
      {!insideMaterial && <blockquote>{hit.excerpt}</blockquote>}
      <p className="context-preview">{hit.context.summary}</p>
      {!insideMaterial && hit.metadata_excerpt && <p className="material-meta">Metadados: {hit.metadata_excerpt}</p>}
      <div className="material-actions">
        <button type="button" className="primary" onClick={() => onOpen(hit, false)}>Abrir contexto</button>
        <button type="button" onClick={() => onOpen(hit, true)} title="Abrir outro painel para comparar">Comparar ao lado</button>
      </div>
      {!insideMaterial && <details className="result-source"><summary>Fonte</summary><p>{hit.url}</p></details>}
    </article>)}
    {(page > 0 || results.has_more) && <nav className="result-pagination" aria-label="Páginas de contextos">
      <button type="button" disabled={busy || page === 0} onClick={() => onPage(page - 1)}>← Anteriores</button>
      <span>Página {page + 1}</span>
      <button type="button" disabled={busy || !results.has_more} onClick={() => onPage(page + 1)}>Próximos →</button>
    </nav>}
  </>;
}

function RevisionContexts({ repository, revision, onOpen }: {
  repository: MaterialRepository;
  revision: string;
  onOpen: OpenContext;
}) {
  const [page, setPage] = useState(0);
  const [response, setResponse] = useState<{ page: number; results: SearchPage } | { page: number; error: string } | null>(null);
  const top = useRef<HTMLDivElement>(null);
  useEffect(() => {
    let active = true;
    void repository.search({ ...emptySearch, revision, page }).then(
      results => { if (active) setResponse({ page, results }); },
      (error: unknown) => {
        if (active) setResponse({ page, error: typeof error === 'string' ? error : 'Não foi possível carregar os contextos.' });
      },
    );
    return () => { active = false; };
  }, [repository, revision, page]);

  const current = response?.page === page ? response : null;
  return <section aria-label="Contextos de aprendizagem" aria-busy={!current}>
    <div ref={top} className="library-result-controls">Contextos de aprendizagem</div>
    {!current && <p role="status" className="loading-state">Carregando contextos…</p>}
    {current && 'error' in current && <p role="alert" className="reader-error">{current.error}</p>}
    {current && 'results' in current && (current.results.hits.length ?
      <ContextResults results={current.results} page={page} busy={false} insideMaterial onOpen={onOpen}
        onPage={next => { setPage(next); top.current?.scrollIntoView({ block: 'nearest' }); }} /> :
      <p className="loading-state">Nenhum contexto disponível neste material.</p>)}
  </section>;
}

export function MaterialContexts({ material, revisions, repository, onBack, onOpen }: {
  material: Material;
  revisions: Material[];
  repository: MaterialRepository;
  onBack(): void;
  onOpen: OpenContext;
}) {
  const [revision, setRevision] = useState(material.revision);
  const heading = useRef<HTMLHeadingElement>(null);
  useEffect(() => { heading.current?.focus(); }, []);
  const previous = revisions.filter(item => !item.active);
  return <div className="library-scroll material-contents">
    <header className="material-contents-heading">
      <button type="button" className="text-button" onClick={onBack}>← Voltar ao acervo</button>
      <h2 ref={heading} tabIndex={-1}>{material.title}</h2>
      {previous.length > 0 && <label>Revisão dos contextos
        <select value={revision} onChange={event => setRevision(event.target.value)}>
          <option value={material.revision}>Atual · {material.source.material_version_id}</option>
          {previous.map((item, index) => <option key={item.revision} value={item.revision}>
            Anterior {index + 1} · {item.source.material_version_id}
          </option>)}
        </select>
      </label>}
    </header>
    <RevisionContexts key={revision} repository={repository} revision={revision} onOpen={onOpen} />
  </div>;
}
