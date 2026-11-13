import { useEffect, useRef, useState } from 'react';
import { resolvePassage } from '../application/resolvePassage';
import type { BibleRepository, Catalog, SearchResult } from '../application/ports/BibleRepository';
import type { BibleEdition, ChapterContent, ChapterOption, ChapterRequest } from '../domain/edition';
import type { DescriptiveAddress, PassageReference } from '../domain/passage';

interface Selection {
  edition: BibleEdition;
  canon: string | null;
  catalog: Catalog;
  bookId: string | null;
  chapters: readonly ChapterOption[];
}

interface Reading {
  edition: BibleEdition;
  location: ChapterRequest;
  content: ChapterContent;
  target: string | null;
  focusHeading: boolean;
}

interface SearchPage {
  snapshot: string;
  canon: string;
  query: string;
  page: number;
  result: SearchResult;
}

const messages = {
  edition_not_installed: 'Esta edição não está instalada. Selecione uma edição disponível.',
  book_missing: 'Este livro está indisponível na edição ou no cânon selecionado. Escolha outro livro ou edição.',
  chapter_missing: 'O capítulo esperado está ausente no acervo local. Tente outro capítulo.',
  missing_content: 'A passagem correspondente está indisponível. Escolha outra passagem.',
  unknown_mapping: 'A correspondência entre as edições é desconhecida. Escolha uma passagem na nova edição.',
  ambiguous_mapping: 'A passagem tem correspondências conflitantes. Escolha uma passagem na nova edição.',
};

function errorMessage(error: unknown): string {
  return typeof error === 'string' ? error :
    error instanceof Error ? error.message : 'A biblioteca local encontrou uma falha.';
}

async function selectionFor(
  repository: BibleRepository, edition: BibleEdition, canon: string | null, bookId: string | null = null,
): Promise<Selection> {
  const catalog = await repository.listCatalog(edition.snapshot, canon);
  const chapters = canon && bookId ? await repository.listChapters({ snapshot: edition.snapshot, canon, bookId }) : [];
  return { edition, canon, catalog, bookId, chapters };
}

async function loadReading(
  repository: BibleRepository, edition: BibleEdition, location: ChapterRequest, target: string | null = null,
  focusHeading = false,
): Promise<Reading> {
  const result = await repository.readChapter(location);
  if (result.status === 'unavailable') throw new Error(messages[result.reason]);
  if (target && !result.content.verses.some((verse) => verse.sourceLabel === target)) {
    throw new Error('O versículo esperado está ausente no capítulo.');
  }
  return { edition, location, content: result.content, target, focusHeading };
}

type ReadingRestore = ChapterRequest & { verse: string | null };
async function initialize(repository: BibleRepository, address?: DescriptiveAddress, restored?: ReadingRestore) {
  const { editions, preferences } = await repository.openLibrary();
  const saved = restored ?? (preferences.status === 'ready' ? preferences.value.location : null);
  const savedEdition = editions.find((edition) => edition.snapshot === saved?.snapshot);
  const edition = savedEdition ?? editions[0];
  const fontSize = preferences.status === 'ready' || preferences.status === 'unavailable' ?
    preferences.value.fontSize : 20;
  let notice = '';
  if (preferences.status === 'invalid') notice = 'As preferências salvas estão inválidas. Escolha uma passagem para começar.';
  if (preferences.status === 'unavailable') notice = 'A edição ou passagem salva está indisponível. Escolha uma edição e uma passagem.';
  if (!edition) return { editions, selection: null, reading: null, fontSize, notice };
  if (address) {
    const available = await repository.listCatalog(edition.snapshot, null);
    const canon = available.canons[0]?.id;
    if (!canon) throw new Error(messages.book_missing);
    const next = await selectionFor(repository, edition, canon);
    const book = next.catalog.books.find(item => item.sourceCode === address.bookId && item.title);
    if (!book) throw new Error(messages.book_missing);
    const selected = await selectionFor(repository, edition, canon, book.id);
    const location = { snapshot: edition.snapshot, canon, bookId: book.id, chapter: address.chapter ?? selected.chapters[0]?.number ?? 1 };
    const reading = await loadReading(repository, edition, location, address.verse, true);
    await repository.savePreferences({ location, fontSize });
    return { editions, selection: selected, reading, fontSize, notice: 'Consulta por endereço sugerido. Correspondência com a BLIVRE não verificada; edição citada e versificação desconhecidas.' };
  }
  if (saved && savedEdition) {
    try {
      const location: ChapterRequest = { snapshot: saved.snapshot, canon: saved.canon, bookId: saved.bookId, chapter: saved.chapter };
      const [selection, reading] = await Promise.all([
        selectionFor(repository, savedEdition, saved.canon, saved.bookId),
        loadReading(repository, savedEdition, location, restored?.verse ?? null),
      ]);
      return { editions, selection, reading, fontSize, notice };
    } catch (error) {
      notice = 'Não foi possível retomar a passagem. ' + errorMessage(error);
    }
  }
  const selection = await selectionFor(repository, edition, null);
  if (preferences.status === 'absent' && !restored) {
    const canon = selection.catalog.canons.find(c => c.id === 'protestant')?.id ?? selection.catalog.canons[0]?.id;
    if (canon) {
      const catalog = await selectionFor(repository, edition, canon);
      const first = catalog.catalog.books.find(book => book.title !== null);
      if (first) {
        const next = await selectionFor(repository, edition, canon, first.id);
        const chapter = next.chapters[0];
        if (chapter) {
          const location = { snapshot: edition.snapshot, canon, bookId: first.id, chapter: chapter.number };
          const reading = await loadReading(repository, edition, location);
          await repository.savePreferences({ location, fontSize });
          return { editions, selection: next, reading, fontSize, notice };
        }
      }
    }
  }
  return { editions, selection, reading: null, fontSize, notice };
}

export function useBibleReader(repository: BibleRepository, address?: DescriptiveAddress, initialReading?: ReadingRestore) {
  const [restored] = useState(initialReading);
  const [editions, setEditions] = useState<readonly BibleEdition[]>([]);
  const [selection, setSelection] = useState<Selection | null>(null);
  const [reading, setReading] = useState<Reading | null>(null);
  const [fontSize, setFontSize] = useState(20);
  const [notice, setNotice] = useState('');
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(true);
  const [resolvedAddress, setResolvedAddress] = useState<DescriptiveAddress | undefined>();
  const [busy, setBusy] = useState(false);
  const [attempt, setAttempt] = useState(0);
  const [searchPage, setSearchPage] = useState<SearchPage | null>(null);
  const [showResults, setShowResults] = useState(false);
  const [mappedTargets, setMappedTargets] = useState<readonly PassageReference[]>([]);
  const operationActive = useRef(false);

  useEffect(() => {
    let active = true;
    void initialize(repository, address, restored).then((data) => {
      if (!active) return;
      setEditions(data.editions);
      setSelection(data.selection);
      setReading(data.reading);
      setFontSize(data.fontSize);
      setNotice(data.notice);
    }, (failure: unknown) => {
      if (active) setError(errorMessage(failure));
    }).finally(() => {
      if (active) { setLoading(false); setResolvedAddress(address); }
    });
    return () => { active = false; };
  }, [repository, attempt, address, restored]);

  async function run(operation: () => Promise<void>, clearNotice = true) {
    if (operationActive.current) return;
    operationActive.current = true;
    setBusy(true);
    setError('');
    if (clearNotice) setNotice('');
    try {
      await operation();
    } catch (failure) {
      setError(errorMessage(failure));
    } finally {
      operationActive.current = false;
      setBusy(false);
    }
  }

  async function open(next: Selection, location: ChapterRequest, target: string | null = null, focusHeading = false) {
    const loaded = await loadReading(repository, next.edition, location, target, focusHeading);
    setSelection(next);
    setReading(loaded);
    setMappedTargets([]);
    setShowResults(false);
    await repository.savePreferences({ location, fontSize });
  }

  async function openReference(next: Selection, reference: PassageReference) {
    if (!next.canon) return;
    const book = next.catalog.books.find((item) => item.sourceCode === reference.bookId);
    if (!book?.title) throw new Error(messages.missing_content);
    const selected = await selectionFor(repository, next.edition, next.canon, book.id);
    const chapter = reference.scope === 'chapter' ? reference.chapter :
      reference.scope === 'verse' ? reference.position.chapter :
      reference.scope === 'verse_range' ? reference.start.chapter : selected.chapters[0]?.number;
    const target = reference.scope === 'verse' ? reference.position.verseLabel :
      reference.scope === 'verse_range' ? reference.start.verseLabel : null;
    if (!chapter) throw new Error(messages.missing_content);
    await open(selected, { snapshot: next.edition.snapshot, canon: next.canon, bookId: book.id, chapter }, target);
  }

  function selectEdition(snapshot: string) {
    const edition = editions.find((item) => item.snapshot === snapshot);
    if (!edition || !selection || edition.snapshot === selection.edition.snapshot) return;
    void run(async () => {
      const available = await selectionFor(repository, edition, null);
      const canon = available.catalog.canons.some((profile) => profile.id === selection.canon) ? selection.canon : null;
      const next = canon ? await selectionFor(repository, edition, canon) : available;
      setSelection(next);
      setShowResults(false);
      setMappedTargets([]);
      if (!reading || !canon) return;

      const base = { versificationId: reading.edition.versificationId, bookId: reading.content.sourceCode };
      const reference: PassageReference = reading.target ? {
        ...base, scope: 'verse', position: { chapter: reading.location.chapter, verseLabel: reading.target },
      } : { ...base, scope: 'chapter', chapter: reading.location.chapter };
      const result = await resolvePassage(reference, edition, canon, repository);
      if (result.status === 'unresolved') {
        setNotice(messages[result.reason]);
      } else if (result.references.length === 1 && result.references[0]) {
        await openReference(next, result.references[0]);
      } else {
        setMappedTargets(result.references);
        setNotice('Escolha uma das passagens correspondentes na edição selecionada.');
      }
    });
  }

  function selectCanon(canon: string) {
    if (!selection) return;
    void run(async () => {
      const next = await selectionFor(repository, selection.edition, canon);
      setSelection(next);
      setShowResults(false);
      setMappedTargets([]);
      if (reading?.location.snapshot !== next.edition.snapshot) return;
      const book = next.catalog.books.find((item) => item.id === reading.location.bookId);
      if (!book?.title) {
        setNotice('A passagem aberta está fora da cobertura do cânon selecionado. Escolha outro livro.');
        return;
      }
      if (book.sourceCode !== reading.content.sourceCode) {
        setNotice('O novo cânon usa outro texto para este livro. Escolha a passagem para continuar.');
        return;
      }
      const selected = await selectionFor(repository, next.edition, canon, book.id);
      await open(selected, { ...reading.location, canon }, reading.target);
    });
  }

  function selectBook(bookId: string) {
    if (!selection?.canon || !bookId) return;
    const { canon, edition } = selection;
    void run(async () => {
      const next = await selectionFor(repository, edition, canon, bookId);
      setSelection(next);
      setShowResults(false);
      setMappedTargets([]);
      const first = next.chapters[0];
      if (!first) {
        setNotice(messages.book_missing);
        return;
      }
      await open(next, { snapshot: edition.snapshot, canon, bookId, chapter: first.number });
    });
  }

  function navigate(location: ChapterRequest, target: string | null = null, focusHeading = false) {
    const edition = editions.find((item) => item.snapshot === location.snapshot);
    if (!edition) return;
    void run(async () => {
      const next = selection?.edition.snapshot === location.snapshot && selection.canon === location.canon &&
        selection.bookId === location.bookId ? selection :
        await selectionFor(repository, edition, location.canon, location.bookId);
      await open(next, location, target, focusHeading);
    });
  }

  function resizeFont(delta: number) {
    const next = Math.max(16, Math.min(32, fontSize + delta));
    if (next === fontSize) return;
    void run(async () => {
      setFontSize(next);
      await repository.savePreferences({ location: reading?.location ?? null, fontSize: next });
    }, false);
  }

  function search(query: string, page = 0) {
    if (!selection?.canon) return;
    const { edition, canon } = selection;
    void run(async () => {
      setSearchPage(null);
      setShowResults(true);
      const result = await repository.search(edition.snapshot, canon, query, page);
      setSearchPage({ snapshot: edition.snapshot, canon, query, page, result });
    }, false);
  }

  return {
    editions, selection, reading, fontSize, notice, error,
    loading: loading || address!==resolvedAddress, busy: busy || address!==resolvedAddress,
    showResults, mappedTargets,
    searchPage: searchPage?.snapshot === selection?.edition.snapshot && searchPage?.canon === selection?.canon ?
      searchPage : null,
    retry() { setError(''); setLoading(true); setAttempt(attempt + 1); },
    selectEdition, selectCanon, selectBook, navigate, resizeFont, search, setShowResults,
    selectMapped(reference: PassageReference) {
      if (selection) void run(() => openReference(selection, reference));
    },
  };
}
