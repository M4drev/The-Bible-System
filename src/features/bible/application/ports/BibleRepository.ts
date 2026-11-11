import type { BibleEdition, CanonBook, CanonProfile, ChapterContent, ChapterOption, ChapterRequest } from '../../domain/edition';

export type ChapterResult =
  | { readonly status: 'available'; readonly content: ChapterContent }
  | {
      readonly status: 'unavailable';
      readonly reason: 'edition_not_installed' | 'book_missing' | 'chapter_missing';
    };

export interface Preferences {
  readonly location: ChapterRequest | null;
  readonly fontSize: number;
}

export type SavedPreferences =
  | { readonly status: 'absent' | 'invalid' }
  | { readonly status: 'ready' | 'unavailable'; readonly value: Preferences };

export interface Library {
  readonly editions: readonly BibleEdition[];
  readonly preferences: SavedPreferences;
}

export interface Catalog {
  readonly canons: readonly CanonProfile[];
  readonly books: readonly CanonBook[];
}

export interface SearchHit {
  readonly bookId: string;
  readonly bookTitle: string;
  readonly chapter: number;
  readonly chapterLabel: string;
  readonly verseLabel: string;
  readonly ordinal: number;
  readonly text: string;
}

export type SearchResult =
  | { readonly status: 'no_terms' }
  | { readonly status: 'results'; readonly hits: readonly SearchHit[]; readonly hasMore: boolean };

export interface BibleRepository {
  openLibrary(): Promise<Library>;
  listCatalog(snapshot: string, canon: string | null): Promise<Catalog>;
  listChapters(context: Omit<ChapterRequest, 'chapter'>): Promise<readonly ChapterOption[]>;
  readChapter(location: ChapterRequest): Promise<ChapterResult>;
  referenceExists(location: ChapterRequest, verseLabels: readonly string[]): Promise<boolean>;
  search(snapshot: string, canon: string, query: string, page: number): Promise<SearchResult>;
  savePreferences(value: Preferences): Promise<void>;
}
