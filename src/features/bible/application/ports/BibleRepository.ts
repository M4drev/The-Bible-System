import type { BibleEdition, ChapterContent } from '../../domain/edition';
import type { PassageReference, PassageResolution } from '../../domain/passage';

export interface ChapterRequest {
  readonly editionId: string;
  readonly bookId: string;
  readonly chapter: number;
}

export type ChapterResult =
  | { readonly status: 'available'; readonly content: ChapterContent }
  | {
      readonly status: 'unavailable';
      readonly reason: 'edition_not_installed' | 'book_missing' | 'chapter_missing';
    };

/** Contrato: adaptadores validam dados e consultam apenas o acervo instalado. */
export interface BibleRepository {
  listInstalledEditions(): Promise<readonly BibleEdition[]>;
  readChapter(request: ChapterRequest): Promise<ChapterResult>;
  resolvePassage(reference: PassageReference, editionId: string): Promise<PassageResolution>;
}
