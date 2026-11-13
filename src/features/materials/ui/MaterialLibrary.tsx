import { useEffect, useId, useRef, useState } from 'react';
import type { MaterialRepository } from '../application/ports/MaterialRepository';
import type { Catalog, SearchHit, SearchPage, SearchRequest } from '../domain/material';
import { emptySearch, timeLabel } from '../domain/material';
import './MaterialLibrary.css';

function message(error: unknown): string { return typeof error === 'string' ? error : error instanceof Error ? error.message : 'Não foi possível consultar os materiais.'; }
const reasons: Record<string, string> = { text: 'Encontrado na transcrição', metadata: 'Encontrado nos metadados', person: 'Professor associado', passage: 'Passagem relacionada · conferir correspondência' };
const filters = [['', 'Todos'], ['explanation', 'Explicações e aplicações'], ['brief_mention', 'Menções breves'], ['testimony', 'Relatos e testemunhos'], ['related', 'Relacionados']];

export function MaterialLibrary({ repository, initialSearch = emptySearch, onOpen }: {
  repository: MaterialRepository; initialSearch?: SearchRequest; onOpen(hit: SearchHit, beside: boolean): void;
}) {
  const [catalog, setCatalog] = useState<Catalog | null>(null);
  const [request, setRequest] = useState(initialSearch);
  const [results, setResults] = useState<SearchPage | null>(null);
  const [view, setView] = useState<'search' | 'people'>('search');
  const [showFilters, setShowFilters] = useState(false);
  const [hubQuery, setHubQuery] = useState('');
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(true);
  const generation = useRef(0), searchId = useId();
  useEffect(() => {
    let active = true;
    void repository.open().then(async value => {
      const page = await repository.search(initialSearch);
      if (active) { setCatalog(value); setResults(page); setBusy(false); }
    }).catch((failure: unknown) => { if (active) { setError(message(failure)); setBusy(false); } });
    return () => { active = false; };
  }, [repository, initialSearch]);
  async function search(next: SearchRequest) {
    const token = ++generation.current;
    setRequest(next); setBusy(true); setError(''); setView('search');
    try { const page = await repository.search(next); if (token === generation.current) setResults(page); }
    catch (failure) { if (token === generation.current) setError(message(failure)); }
    finally { if (token === generation.current) setBusy(false); }
  }
  return <section className="material-library" aria-label="Consulta de materiais">
    <header className="library-heading"><div><p className="eyebrow">Sua biblioteca</p><h1>Materiais</h1></div><span className="library-total">{catalog ? new Set(catalog.materials.map(m => m.id)).size + ' material(is) offline' : 'Carregando…'}</span></header>
    <nav className="library-destinations" aria-label="Explorar materiais">
      <button type="button" aria-pressed={view === 'search'} onClick={() => setView('search')}>Buscar conteúdos</button><button type="button" aria-pressed={view === 'people'} onClick={() => setView('people')}>Professores</button>
    </nav>
    {error && <p role="alert" className="reader-error">{error}</p>}
    {catalog && view === 'search' && <>
      <form className="library-search" onSubmit={e => { e.preventDefault(); void search({ ...request, page: 0 }); }}>
        <label htmlFor={searchId} className="visually-hidden">Palavras nos materiais</label><input id={searchId} data-testid="material-query" type="search" placeholder="Palavra ou frase…" maxLength={300} value={request.query} onChange={e => setRequest({ ...request, query: e.target.value })} />
        <button type="submit" className="primary" disabled={busy}>Buscar</button><button type="button" aria-expanded={showFilters} onClick={() => setShowFilters(!showFilters)}>Filtros{request.person || request.book || request.revision ? ' ●' : ''}</button>
      </form>
      {showFilters && <form className="material-filters" aria-label="Filtros dos materiais" onSubmit={e => { e.preventDefault(); void search({ ...request, page: 0 }); }}>
        <label>Professor<select value={request.person} onChange={e => void search({ ...request, person: e.target.value, page: 0 })}><option value="">Todos os professores</option>{catalog.people.map(p => <option key={p.id} value={p.id}>{p.name} · {p.count}</option>)}</select></label>
        <label>Livro citado<select value={request.book} onChange={e => setRequest({ ...request, book: e.target.value, chapter: null, verse: null })}><option value="">Todos os livros</option>{catalog.books.map(b => <option key={b.id} value={b.id}>{b.name}</option>)}</select></label>
        <div className="passage-coordinates"><label>Capítulo<input type="number" min={1} disabled={!request.book} value={request.chapter ?? ''} onChange={e => setRequest({ ...request, chapter: e.target.value ? Number(e.target.value) : null, verse: null })} /></label><label>Versículo<input disabled={!request.chapter} value={request.verse ?? ''} onChange={e => setRequest({ ...request, verse: e.target.value || null })} /></label></div>
        <label>Versão do material<select value={request.revision} onChange={e => void search({ ...request, revision: e.target.value, page: 0 })}><option value="">Revisões atuais</option>{catalog.materials.map(m => <option key={m.revision} value={m.revision}>{m.title} · {m.source.material_version_id}</option>)}</select></label>
        <div className="material-actions"><button type="submit" disabled={busy}>Aplicar passagem</button><button type="button" onClick={() => void search(emptySearch)}>Limpar filtros</button></div>
      </form>}
      <div className="library-result-controls"><label>Conteúdo<select value={request.category} onChange={e => void search({ ...request, category: e.target.value, page: 0 })}>{filters.map(([value, label]) => <option key={value} value={value}>{label}</option>)}</select></label><span>{busy ? 'Buscando…' : results ? results.hits.length + ' contextos nesta página' : ''}</span></div>
      {(request.person || request.book) && <p className="active-filter">{catalog.people.find(p => p.id === request.person)?.name} {request.book && `${catalog.books.find(b => b.id === request.book)?.name ?? request.book} ${request.chapter ?? ''}${request.verse ? ':' + request.verse : ''}`}</p>}
      <div className="library-scroll" aria-label="Resultados dos materiais" aria-busy={busy}>
        {results?.hits.map(hit => <article className="material-card" key={hit.revision + hit.context.id}>
          <p className="material-meta result-origin">{hit.material_title}</p><h2>{hit.context.title}</h2><p className="result-reason"><span>{timeLabel(hit.start_ms)} — {timeLabel(hit.end_ms)}</span> · {reasons[hit.reason]}</p>
          <blockquote>{hit.excerpt}</blockquote><p className="context-preview">{hit.context.summary}</p>{hit.metadata_excerpt && <p className="material-meta">Metadados: {hit.metadata_excerpt}</p>}
          <div className="material-actions"><button type="button" className="primary" onClick={() => onOpen(hit, false)}>Abrir contexto</button><button type="button" onClick={() => onOpen(hit, true)} title="Abrir outro painel para comparar">Comparar ao lado</button></div>
          <details className="result-source"><summary>Fonte</summary><p>{hit.url}</p></details>
        </article>)}
        {!busy && !results?.hits.length && <div className="library-empty"><h2>{catalog.materials.length ? 'Nenhum contexto encontrado' : 'Sua biblioteca está vazia'}</h2><p>{catalog.materials.length ? 'Tente outra palavra ou ajuste os filtros.' : 'Nenhum material preparado está instalado nesta biblioteca.'}</p><button type="button" onClick={() => void search(emptySearch)}>Ver todos os conteúdos</button></div>}
        {results && <nav className="result-pagination" aria-label="Páginas de materiais"><button type="button" disabled={busy || request.page === 0} onClick={() => void search({ ...request, page: request.page - 1 })}>← Anteriores</button><span>Página {request.page + 1}</span><button type="button" disabled={busy || !results.has_more} onClick={() => void search({ ...request, page: request.page + 1 })}>Próximos →</button></nav>}
      </div>
    </>}
    {catalog && view !== 'search' && <>
      <label className="hub-search">Encontrar professor<input type="search" value={hubQuery} onChange={e => setHubQuery(e.target.value)} /></label>
      <div className="library-scroll material-hubs" aria-label="Professores disponíveis">
        {catalog.people.filter(h => h.name.toLocaleLowerCase('pt').includes(hubQuery.toLocaleLowerCase('pt'))).map(hub => <article key={hub.id} className="hub-row"><div><h2>{hub.name}</h2><p>{hub.count} {hub.count === 1 ? 'material disponível' : 'materiais disponíveis'}</p></div><button type="button" onClick={() => void search({ ...emptySearch, person: hub.id })}>Consultar →</button>{hub.links?.filter(l => /^https?:\/\//.test(l.url)).map(l => <a key={l.url} href={l.url} target="_blank" rel="noreferrer">Perfil · fonte externa ↗</a>)}</article>)}
        <p className="material-meta">Associação por cadastro. Não identifica quem pronunciou cada fala. As contagens consideram materiais distintos disponíveis localmente.</p>
      </div>
    </>}
    {!catalog && busy && <p role="status" className="loading-state">Preparando a consulta local…</p>}
  </section>;
}

export function RelatedMaterials({ repository, book, chapter, verse, onOpen }: { repository: MaterialRepository; book: string; chapter: number; verse: string | null; onOpen(hit: SearchHit): void }) {
  const [result, setResult] = useState<SearchPage | null>(null), [error, setError] = useState(''), [category, setCategory] = useState('');
  useEffect(() => {
    let active = true;
    void repository.open().then(() => repository.search({ ...emptySearch, book, chapter, verse, category })).then(value => { if (active) { setResult(value); setError(''); } }, (failure: unknown) => { if (active) setError(message(failure)); });
    return () => { active = false; };
  }, [repository, book, chapter, verse, category]);
  return <div className="related-materials"><label>Mostrar<select value={category} onChange={e => setCategory(e.target.value)}>{filters.map(([value, label]) => <option key={value} value={value}>{label}</option>)}</select></label>
    {error ? <p role="alert">{error}</p> : result ? <>
      {!result.hits.length && <p>Nenhum material local relacionado a esta passagem.</p>}{result.hits.length > 0 && <p className="material-meta">Referências sugeridas · correspondência não verificada.</p>}
      {result.hits.map(hit => <article key={hit.revision + hit.context.id}><h3>{hit.context.title}</h3><p>{hit.material_title}</p><button type="button" onClick={() => onOpen(hit)}>Abrir contexto · {timeLabel(hit.start_ms)} ↗</button></article>)}
    </> : <p role="status">Consultando materiais…</p>}
  </div>;
}
