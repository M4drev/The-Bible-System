export interface BibleEdition {
  readonly id: string;
  readonly title: string;
  readonly abbreviation: string;
  readonly language: string;
  readonly snapshot: string;
  readonly versificationId: string;
  readonly sourceUrl: string;
  readonly license: string;
}

/** Um perfil organiza livros; não acrescenta conteúdo a uma edição. */
export interface CanonProfile {
  readonly id: string;
  readonly title: string;
  readonly bookIds: readonly string[];
}

export interface ChapterContent {
  readonly editionId: string;
  readonly versificationId: string;
  readonly bookId: string;
  readonly chapter: number;
  readonly verses: readonly {
    readonly id: string;
    readonly sourceLabel: string;
    readonly ordinal: number;
    readonly text: string;
  }[];
}
