import { useEffect, useRef, useState } from 'react';
import type { FormEvent, ReactNode } from 'react';
import type { BibleRepository } from '../application/ports/BibleRepository';
import type { DescriptiveAddress, PassageReference } from '../domain/passage';
import type { ChapterRequest } from '../domain/edition';
import { BibleLibraryEmpty } from './BibleLibraryEmpty';
import { ReadingText } from './ReadingText';
import { useBibleReader } from './useBibleReader';
import './BibleReader.css';

function mappedLabel(reference: PassageReference): string {
  switch (reference.scope) {
    case 'book': return reference.bookId;
    case 'chapter': return reference.bookId + ' ' + reference.chapter;
    case 'verse': return reference.bookId + ' ' + reference.position.chapter + ':' + reference.position.verseLabel;
    case 'verse_range': return reference.bookId + ' ' + reference.start.chapter + ':' + reference.start.verseLabel +
      '–' + reference.end.chapter + ':' + reference.end.verseLabel;
  }
}

export function BibleReader({ repository, address, materialView, materialsVisible = false, onMaterials, onBible, related, embedded = false, panelId = '', initialReading, onReadingChange }: {
  repository: BibleRepository;
  address?: DescriptiveAddress;
  materialView?: ReactNode;
  materialsVisible?: boolean;
  onMaterials?(): void;
  onBible?(): void;
  related?(book: string, chapter: number, verse: string | null, returnToReading: () => void): ReactNode;
  embedded?: boolean; panelId?: string;
  initialReading?: ChapterRequest & { verse: string | null };
  onReadingChange?(location: ChapterRequest & { verse: string | null }, title: string): void;
}) {
  const reader = useBibleReader(repository, address, initialReading);
  const { selection, reading, searchPage, busy } = reader;
  const [query, setQuery] = useState('');
  const [paneView, setPaneView] = useState<{ address: DescriptiveAddress | undefined; mode: 'reading' | 'materials' }>({ address, mode: 'reading' });
  const paneMode = paneView.address === address ? paneView.mode : 'reading';
  const setPaneMode = (mode: 'reading' | 'materials') => setPaneView({ address, mode });
  const [materialsOpen, setMaterialsOpen] = useState(() => matchMedia('(min-width: 56rem)').matches);
  const searchField = useRef<HTMLInputElement>(null);
  const resultsHeading = useRef<HTMLHeadingElement>(null);
  const chapterHeading = useRef<HTMLHeadingElement>(null);
  const readingArea = useRef<HTMLElement>(null);
  useEffect(() => {
    if (reading && !reading.target && readingArea.current) readingArea.current.scrollTop = 0;
    if (reading?.focusHeading) chapterHeading.current?.focus();
  }, [reading]);
  useEffect(() => {
    if (reading) onReadingChange?.({ ...reading.location, verse: reading.target }, reading.content.bookTitle + ' ' + reading.content.sourceLabel + ' · ' + reading.edition.abbreviation);
  }, [reading, onReadingChange]);
  const chapter = reading && selection?.edition.snapshot === reading.location.snapshot &&
    selection.canon === reading.location.canon && selection.bookId === reading.location.bookId ?
    reading.location.chapter : '';
  const reference = reading ? reading.content.bookTitle + ' ' + reading.content.sourceLabel : '';
  const result = searchPage?.result;
  const linked = reading && related ? related(reading.content.sourceCode, reading.location.chapter, reading.target, () => {
    setPaneMode('reading');
  }) : <p>Nenhum material local relacionado a esta passagem.</p>;

  function submit(event: FormEvent) {
    event.preventDefault();
    setPaneMode('reading');
    reader.search(query);
  }

  return (
    <div className={embedded ? 'bible-panel' : 'app-shell'}>
      {!embedded && <a className="skip-link" href="#main-content">Ir para o conteúdo</a>}
      {!embedded && <aside className="app-sidebar">
        <p className="app-name">The Bible System</p>
        <nav aria-label="Estudo">
          <a href="#main-content" aria-current={!materialsVisible && !reader.showResults ? 'page' : undefined}
            onClick={() => { reader.setShowResults(false); onBible?.(); }}>Bíblia</a>
          <button type="button" disabled={!selection?.canon} onClick={() => { onBible?.(); requestAnimationFrame(() => searchField.current?.focus()); }}>Buscar</button>
          {onMaterials && <button type="button" aria-current={materialsVisible ? 'page' : undefined} onClick={onMaterials}>Materiais</button>}
        </nav>
        {reader.editions.length > 0 && (
          <p className="library-count">{reader.editions.length} {reader.editions.length === 1 ? 'edição local' : 'edições locais'}</p>
        )}
      </aside>}
      <div id={panelId + 'main-content'} className="app-main" tabIndex={-1}>
        <div hidden={!materialsVisible}>{materialView}</div>
        <div hidden={materialsVisible} className="reader-pane-content">
        <header className="reader-header">
          <h1>Bíblia</h1>
          {selection && <span className="offline-status">Disponível offline</span>}
        </header>
        {reader.loading && <p role="status">Preparando a biblioteca local…</p>}
        {reader.error && <p className="reader-error" role="alert">{reader.error}</p>}
        {reader.notice && <p className="reader-notice" role="status">{reader.notice}</p>}
        {!reader.loading && !selection && (
          reader.error ? <button type="button" onClick={reader.retry}>Tentar novamente</button> : <BibleLibraryEmpty />
        )}
        {selection && (
          <>
            <fieldset className="reader-selectors" disabled={busy}>
              <legend className="visually-hidden">Selecionar passagem</legend>
              <label>Edição
                <select value={selection.edition.snapshot} onChange={(event) => reader.selectEdition(event.target.value)}>
                  {reader.editions.map((edition) => (
                    <option value={edition.snapshot} key={edition.snapshot}>
                      {edition.abbreviation}
                    </option>
                  ))}
                </select>
              </label>
              <label>Cânon
                <select value={selection.canon ?? ''} onChange={(event) => reader.selectCanon(event.target.value)}>
                  <option value="" disabled>Escolher cânon</option>
                  {selection.catalog.canons.map((canon) => <option key={canon.id} value={canon.id}>{canon.title}</option>)}
                </select>
              </label>
              <label>Livro
                <select value={selection.bookId ?? ''} disabled={!selection.canon} onChange={(event) => reader.selectBook(event.target.value)}>
                  <option value="" disabled>Escolher livro</option>
                  {selection.catalog.books.map((book) => (
                    <option key={book.id} value={book.id}>{book.title ?? book.sourceCode + ' · indisponível'}</option>
                  ))}
                </select>
              </label>
              <label>Capítulo
                <select value={chapter} disabled={!selection.chapters.length} onChange={(event) => {
                  if (!selection.canon || !selection.bookId) return;
                  reader.navigate({
                    snapshot: selection.edition.snapshot, canon: selection.canon,
                    bookId: selection.bookId, chapter: Number(event.target.value),
                  });
                }}>
                  <option value="" disabled>Escolher capítulo</option>
                  {selection.chapters.map((option) => (
                    <option key={option.number} value={option.number}>{option.sourceLabel}</option>
                  ))}
                </select>
              </label>
            </fieldset>
            {reader.mappedTargets.length > 0 && (
              <ul className="mapped-passages">
                {reader.mappedTargets.map((target) => (
                  <li key={mappedLabel(target)}><button type="button" disabled={busy}
                    onClick={() => reader.selectMapped(target)}>{mappedLabel(target)}</button></li>
                ))}
              </ul>
            )}
            <form className="reader-search" onSubmit={submit}>
              <label className="visually-hidden" htmlFor={panelId + 'reader-search-query'}>Palavras para buscar</label>
              <input id={panelId + 'reader-search-query'} type="search" ref={searchField}
                placeholder={'Buscar palavras na ' + selection.edition.abbreviation}
                value={query} maxLength={200} disabled={!selection.canon}
                onChange={(event) => setQuery(event.target.value)} />
              <button type="submit" className="primary" disabled={busy || !selection.canon}>Buscar</button>
            </form>
            {busy && <p role="status" className="visually-hidden">Carregando…</p>}
            {searchPage && !reader.showResults && (
              <button type="button" className="text-button" onClick={() => {
                reader.setShowResults(true);
                requestAnimationFrame(() => resultsHeading.current?.focus());
              }}>Voltar aos resultados da busca</button>
            )}
            {reader.showResults && (
              <section aria-labelledby={panelId + 'search-results-title'} className="reader-search-results">
                <h2 id={panelId + 'search-results-title'} tabIndex={-1} ref={resultsHeading}>Resultados da busca</h2>
                {reading && <button type="button" onClick={() => reader.setShowResults(false)}>Voltar à leitura</button>}
                {result?.status === 'no_terms' && <p role="status">Digite ao menos uma palavra para buscar.</p>}
                {result?.status === 'results' && (
                  <>
                    <p role="status">{result.hits.length ?
                      selection.edition.abbreviation + ' · Página ' + ((searchPage?.page ?? 0) + 1) :
                      'Nenhum versículo encontrado.'}</p>
                    <ol className="search-results">
                      {result.hits.map((hit) => (
                        <li key={hit.bookId + ':' + hit.chapter + ':' + hit.ordinal}>
                          <button type="button" disabled={busy} onClick={() => {
                            if (!searchPage) return;
                            reader.navigate({
                              snapshot: searchPage.snapshot, canon: searchPage.canon, bookId: hit.bookId, chapter: hit.chapter,
                            }, hit.verseLabel);
                          }}>
                            <strong>{hit.bookTitle} {hit.chapterLabel}:{hit.verseLabel}</strong>
                            <span>{hit.text}</span>
                          </button>
                        </li>
                      ))}
                    </ol>
                    {searchPage && (searchPage.page > 0 || result.hasMore) && (
                      <nav className="reader-pagination" aria-label="Páginas de resultados">
                        <button type="button" disabled={busy || searchPage.page === 0}
                          onClick={() => reader.search(searchPage.query, searchPage.page - 1)}>Página anterior</button>
                        <button type="button" disabled={busy || !result.hasMore}
                          onClick={() => reader.search(searchPage.query, searchPage.page + 1)}>Próxima página</button>
                      </nav>
                    )}
                  </>
                )}
              </section>
            )}
            {!reader.showResults && reading && embedded && <nav className="bible-content-tabs" aria-label="Consultar passagem"><button type="button" aria-pressed={paneMode === 'reading'} onClick={() => setPaneMode('reading')}>Leitura</button><button type="button" aria-pressed={paneMode === 'materials'} onClick={() => setPaneMode('materials')}>Materiais relacionados ↗</button></nav>}
            {!reader.showResults && reading && (
              <div className="reader-layout">
                <article ref={readingArea} aria-labelledby={panelId + 'chapter-title'} className="reading" hidden={embedded && paneMode !== 'reading'}>
                  <header className="reading-header">
                    <div>
                      <h2 id={panelId + 'chapter-title'} tabIndex={-1} ref={chapterHeading}>{reference}</h2>
                      <p className="reading-edition">{reading.edition.title} · {reading.edition.abbreviation}</p>
                    </div>
                    <div role="group" aria-label="Tamanho do texto" className="font-controls">
                      <button type="button" aria-label="Diminuir fonte" disabled={busy || reader.fontSize <= 16}
                        onClick={() => reader.resizeFont(-2)}>A−</button>
                      <button type="button" aria-label="Aumentar fonte" disabled={busy || reader.fontSize >= 32}
                        onClick={() => reader.resizeFont(2)}>A+</button>
                    </div>
                  </header>
                  <ReadingText content={reading.content} target={reading.target} fontSize={reader.fontSize}
                    language={reading.edition.language} />
                  <nav className="reader-pagination" aria-label="Navegação de capítulos">
                    <button type="button" disabled={busy || !reading.content.previous}
                      onClick={() => reading.content.previous && reader.navigate(reading.content.previous, null, true)}>← Anterior</button>
                    <button type="button" className="primary" disabled={busy || !reading.content.next}
                      onClick={() => reading.content.next && reader.navigate(reading.content.next, null, true)}>Próximo →</button>
                  </nav>
                  <details className="reader-details credits" key={reading.edition.snapshot}>
                    <summary>Fonte e créditos</summary>
                    <p>Licença declarada: {reading.edition.license}</p>
                    <pre>{reading.edition.credits}</pre>
                    {reading.edition.sourceNotice && <pre>{reading.edition.sourceNotice}</pre>}
                  </details>
                </article>
                <aside className="materials" aria-label="Materiais relacionados à passagem" hidden={embedded && paneMode !== 'materials'}>
                  {embedded ? <><p className="material-reference">{reference}{reading.target ? ':' + reading.target : ''}</p>{linked}</> : <details className="reader-details" open={materialsOpen}
                    onToggle={(event) => setMaterialsOpen(event.currentTarget.open)}>
                    <summary>Materiais relacionados</summary>
                    <p className="material-reference">{reference}{reading.target ? ':' + reading.target : ''}</p>
                    {linked}
                  </details>}
                </aside>
              </div>
            )}
            {!reader.showResults && !reading && (
              <p>{selection.canon ? 'Escolha um livro para começar a leitura.' : 'Escolha um cânon para começar a leitura.'}</p>
            )}
          </>
        )}
        </div>
      </div>
    </div>
  );
}
