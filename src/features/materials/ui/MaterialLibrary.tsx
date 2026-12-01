import { useEffect, useId, useRef, useState } from 'react';
import type { MaterialRepository } from '../application/ports/MaterialRepository';
import type { Catalog, Material, SearchHit, SearchPage, SearchRequest } from '../domain/material';
import { emptySearch, timeLabel } from '../domain/material';
import { ContextResults, MaterialContexts } from './MaterialContexts';
import './MaterialLibrary.css';

function message(error: unknown): string { return typeof error === 'string' ? error : error instanceof Error ? error.message : 'Não foi possível consultar os materiais.'; }
const filters = [['', 'Todos'], ['explanation', 'Explicações e aplicações'], ['brief_mention', 'Menções breves'], ['testimony', 'Relatos e testemunhos'], ['related', 'Relacionados']];

function mediaLabel(material: Material): string {
  const video = material.media.some(file => file.kind === 'video');
  const audio = material.media.some(file => file.kind === 'audio');
  if (video && audio) return 'Vídeo e áudio';
  if (video) return 'Vídeo';
  if (audio) return 'Áudio';
  return 'Transcrição';
}

export function MaterialLibrary({ repository, onOpen }: {
  repository: MaterialRepository; onOpen(hit: SearchHit, beside: boolean): void;
}) {
  const [catalog, setCatalog] = useState<Catalog | null>(null);
  const [catalogError, setCatalogError] = useState('');
  const [request, setRequest] = useState(emptySearch);
  const [results, setResults] = useState<SearchPage | null>(null);
  const [view, setView] = useState<'library' | 'search' | 'people'>('library');
  const [materialId, setMaterialId] = useState('');
  const [showFilters, setShowFilters] = useState(false);
  const [hubQuery, setHubQuery] = useState('');
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);
  const generation = useRef(0), searchId = useId();
  const libraryButton = useRef<HTMLButtonElement>(null);
  useEffect(() => {
    let active = true;
    void repository.open().then(
      value => { if (active) setCatalog(value); },
      (failure: unknown) => { if (active) setCatalogError(message(failure)); },
    );
    return () => { active = false; };
  }, [repository]);

  const materials = catalog?.materials.filter(item => item.active) ?? [];
  const selected = materials.find(item => item.id === materialId);

  function backToLibrary() {
    setView('library');
    setMaterialId('');
    libraryButton.current?.focus();
  }

  function openSearch() {
    if (!catalog) return;
    if (!results && !busy) void search(request);
    else setView('search');
  }

  async function search(next: SearchRequest) {
    const token = ++generation.current;
    setRequest(next); setBusy(true); setError(''); setView('search');
    try { const page = await repository.search(next); if (token === generation.current) setResults(page); }
    catch (failure) { if (token === generation.current) setError(message(failure)); }
    finally { if (token === generation.current) setBusy(false); }
  }
  return <section className="material-library" aria-label="Consulta de materiais">
    <header className="library-heading"><div><p className="eyebrow">Sua biblioteca</p><h1>Materiais</h1></div>
      {catalog && <span className="library-total">{materials.length} {materials.length === 1 ? 'material offline' : 'materiais offline'}</span>}
    </header>
    <nav className="library-destinations" aria-label="Explorar materiais">
      <button type="button" ref={libraryButton} aria-pressed={view === 'library'} onClick={backToLibrary}>Acervo</button>
      <button type="button" aria-pressed={view === 'search'} onClick={openSearch}>Buscar conteúdos</button>
      <button type="button" aria-pressed={view === 'people'} onClick={() => setView('people')}>Professores</button>
    </nav>
    {catalogError && <p role="alert" className="reader-error">{catalogError}</p>}
    {catalog && view === 'library' && (selected ?
      <MaterialContexts key={selected.id} material={selected}
        revisions={catalog.materials.filter(item => item.id === selected.id)}
        repository={repository} onBack={backToLibrary} onOpen={onOpen} /> :
      <div className="library-scroll">
        {materials.length > 0 ? <ul className="library-materials" aria-label="Materiais do acervo">
          {materials.map(material => <li key={material.id}>
            <button type="button" className="library-material" onClick={() => setMaterialId(material.id)}>
              <span className="library-material-title">{material.title}</span>
              <span className="material-meta">{mediaLabel(material)} · Ver contextos</span>
              <span className="library-material-arrow" aria-hidden="true">→</span>
            </button>
          </li>)}
        </ul> : <div className="library-empty"><h2>Sua biblioteca está vazia</h2><p>Nenhum material preparado está instalado nesta biblioteca.</p></div>}
      </div>)}
    {catalog && view === 'search' && <>
      {error && <p role="alert" className="reader-error">{error}</p>}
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
        {results && <ContextResults results={results} page={request.page} busy={busy} onOpen={onOpen}
          onPage={page => void search({ ...request, page })} />}
        {!busy && results && !results.hits.length && <div className="library-empty">
          <h2>{materials.length ? 'Nenhum contexto encontrado' : 'Sua biblioteca está vazia'}</h2>
          <p>{materials.length ? 'Tente outra palavra ou ajuste os filtros.' : 'Nenhum material preparado está instalado nesta biblioteca.'}</p>
          {materials.length > 0 && <button type="button" onClick={() => void search(emptySearch)}>Ver todos os conteúdos</button>}
        </div>}
      </div>
    </>}
    {catalog && view === 'people' && <>
      <label className="hub-search">Encontrar professor<input type="search" value={hubQuery} onChange={e => setHubQuery(e.target.value)} /></label>
      <div className="library-scroll material-hubs" aria-label="Professores disponíveis">
        {catalog.people.filter(h => h.name.toLocaleLowerCase('pt').includes(hubQuery.toLocaleLowerCase('pt'))).map(hub => <article key={hub.id} className="hub-row"><div><h2>{hub.name}</h2><p>{hub.count} {hub.count === 1 ? 'material disponível' : 'materiais disponíveis'}</p></div><button type="button" onClick={() => void search({ ...emptySearch, person: hub.id })}>Consultar →</button>{hub.links?.filter(l => /^https?:\/\//.test(l.url)).map(l => <a key={l.url} href={l.url} target="_blank" rel="noreferrer">Perfil · fonte externa ↗</a>)}</article>)}
        <p className="material-meta">Associação por cadastro. Não identifica quem pronunciou cada fala. As contagens consideram materiais distintos disponíveis localmente.</p>
      </div>
    </>}
    {!catalog && !catalogError && <p role="status" className="loading-state">Preparando a consulta local…</p>}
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
