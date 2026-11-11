export interface BibleEdition {
  readonly id: string;
  readonly title: string;
  readonly abbreviation: string;
  readonly language: string;
  readonly snapshot: string;
  readonly versificationId: string;
  readonly sourceUrl: string;
  readonly license: string;
  readonly editorialStatus: string;
  readonly credits: string;
  readonly sourceNotice: string;
}

export interface CanonProfile {
  readonly id: string;
  readonly title: string;
}

export interface CanonBook {
  readonly id: string;
  readonly sourceCode: string;
  readonly title: string | null;
}

export interface ChapterRequest {
  readonly snapshot: string;
  readonly canon: string;
  readonly bookId: string;
  readonly chapter: number;
}

export interface ChapterOption {
  readonly number: number;
  readonly sourceLabel: string;
}

export interface Verse {
  readonly sourceLabel: string;
  readonly ordinal: number;
  readonly sourceLocator: string;
  readonly text: string | null;
  readonly style: string;
  readonly paragraphStart: boolean;
}

export interface ChapterContent {
  readonly sourceCode: string;
  readonly bookTitle: string;
  readonly sourceLabel: string;
  readonly verses: readonly Verse[];
  readonly blocks: readonly { id: number; beforeVerse: number; style: string; text: string }[];
  readonly notes: readonly { id: number; verseOrdinal: number | null; kind: string; caller: string; text: string }[];
  readonly previous: ChapterRequest | null;
  readonly next: ChapterRequest | null;
}
