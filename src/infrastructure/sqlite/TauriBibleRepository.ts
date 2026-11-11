import { invoke, isTauri } from '@tauri-apps/api/core';
import type {
  BibleRepository, Catalog, ChapterResult, Library, Preferences, SavedPreferences, SearchHit, SearchResult,
} from '@/features/bible/application/ports/BibleRepository';
import type { BibleEdition, ChapterContent, ChapterOption, ChapterRequest } from '@/features/bible/domain/edition';

type Fields = Record<string, unknown>;

function object(value: unknown): value is Fields {
  return typeof value === 'object' && value !== null && !Array.isArray(value);
}

function strings(value: Fields, ...keys: string[]): boolean {
  return keys.every((key) => typeof value[key] === 'string');
}

function positive(value: unknown): value is number {
  return typeof value === 'number' && Number.isSafeInteger(value) && value > 0;
}

function nullable<T>(value: unknown, valid: (input: unknown) => input is T): value is T | null {
  return value === null || valid(value);
}

function string(value: unknown): value is string {
  return typeof value === 'string';
}

function array<T>(value: unknown, valid: (input: unknown) => input is T): value is T[] {
  return Array.isArray(value) && value.every(valid);
}

function edition(value: unknown): value is BibleEdition {
  return object(value) && strings(value, 'id', 'snapshot', 'title', 'abbreviation', 'language',
    'editorialStatus', 'versificationId', 'sourceUrl', 'license', 'credits', 'sourceNotice');
}

function location(value: unknown): value is ChapterRequest {
  return object(value) && strings(value, 'snapshot', 'canon', 'bookId') && positive(value.chapter);
}

function preferences(value: unknown): value is SavedPreferences {
  if (!object(value)) return false;
  if (value.status === 'absent' || value.status === 'invalid') return true;
  if (value.status !== 'ready' && value.status !== 'unavailable') return false;
  const saved = value.value;
  return object(saved) && nullable(saved.location, location) &&
    positive(saved.fontSize) && saved.fontSize >= 16 && saved.fontSize <= 32 && saved.fontSize % 2 === 0;
}

function library(value: unknown): value is Library {
  return object(value) && array(value.editions, edition) && preferences(value.preferences);
}

function canon(value: unknown): value is Catalog['canons'][number] {
  return object(value) && strings(value, 'id', 'title');
}

function book(value: unknown): value is Catalog['books'][number] {
  return object(value) && strings(value, 'id', 'sourceCode') && nullable(value.title, string);
}

function catalog(value: unknown): value is Catalog {
  return object(value) && array(value.canons, canon) && array(value.books, book);
}

function chapterOption(value: unknown): value is ChapterOption {
  return object(value) && positive(value.number) && strings(value, 'sourceLabel');
}

function verse(value: unknown): value is ChapterContent['verses'][number] {
  return object(value) && strings(value, 'sourceLabel', 'sourceLocator', 'style') &&
    positive(value.ordinal) && nullable(value.text, string) && typeof value.paragraphStart === 'boolean';
}

function block(value: unknown): value is ChapterContent['blocks'][number] {
  return object(value) && positive(value.id) && positive(value.beforeVerse) && strings(value, 'style', 'text');
}

function note(value: unknown): value is ChapterContent['notes'][number] {
  return object(value) && positive(value.id) && nullable(value.verseOrdinal, positive) &&
    strings(value, 'kind', 'caller', 'text');
}

function chapter(value: unknown): value is ChapterResult {
  if (!object(value)) return false;
  if (value.status === 'unavailable') {
    return ['edition_not_installed', 'book_missing', 'chapter_missing'].some((reason) => reason === value.reason);
  }
  const body = value.content;
  return value.status === 'available' && object(body) && strings(body, 'sourceCode', 'bookTitle', 'sourceLabel') &&
    array(body.verses, verse) && body.verses.length > 0 && array(body.blocks, block) && array(body.notes, note) &&
    nullable(body.previous, location) && nullable(body.next, location);
}

function hit(value: unknown): value is SearchHit {
  return object(value) && strings(value, 'bookId', 'bookTitle', 'chapterLabel', 'verseLabel', 'text') &&
    positive(value.chapter) && positive(value.ordinal);
}

function search(value: unknown): value is SearchResult {
  return object(value) && (value.status === 'no_terms' ||
    (value.status === 'results' && array(value.hits, hit) && typeof value.hasMore === 'boolean'));
}

async function request<T>(command: string, args: Fields, valid: (value: unknown) => value is T): Promise<T> {
  const response: unknown = await invoke(command, args);
  if (!valid(response)) throw new Error('A biblioteca local retornou dados inválidos.');
  return response;
}

export const tauriBibleRepository: BibleRepository = {
  async openLibrary() {
    if (!isTauri()) throw new Error('Abra o aplicativo The Bible System para acessar a biblioteca local.');
    return request('open_library', {}, library);
  },
  listCatalog: (snapshot, canonId) => request('list_catalog', { snapshot, canon: canonId }, catalog),
  listChapters: (context) => request('list_chapters', context, (value) => array(value, chapterOption)),
  readChapter: (location) => request('read_chapter', { location }, chapter),
  referenceExists: (location, verseLabels) => request('reference_exists', { location, verseLabels },
    (value): value is boolean => typeof value === 'boolean'),
  search: (snapshot, canon, query, page) => request('search_verses', { snapshot, canon, query, page }, search),
  async savePreferences(value: Preferences) {
    await invoke('save_preferences', { value });
  },
};
