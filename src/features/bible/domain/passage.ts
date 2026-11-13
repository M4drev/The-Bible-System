/** Identidade dentro de uma versificação; não é uma numeração universal. */
interface ReferenceBase {
  readonly versificationId: string;
  /** Código de livro no sistema de versificação da fonte. */
  readonly bookId: string;
}

export interface VersePosition {
  readonly chapter: number;
  /** Preserva rótulos como "3a" ou "3-4"; ordem deve vir do índice da edição. */
  readonly verseLabel: string;
}

/** Endereço descritivo para consulta explícita; não afirma equivalência de versificação. */
export interface DescriptiveAddress { bookId: string; chapter: number | null; verse: string | null }

export type PassageReference = ReferenceBase & (
  | { readonly scope: 'book' }
  | { readonly scope: 'chapter'; readonly chapter: number }
  | { readonly scope: 'verse'; readonly position: VersePosition }
  | {
      readonly scope: 'verse_range';
      readonly start: VersePosition;
      readonly end: VersePosition;
    }
);

/** Sucesso depende de cobertura da edição e de mapeamento explícito, não de texto igual. */
export type PassageResolution =
  | {
      readonly status: 'resolved';
      readonly editionId: string;
      readonly references: readonly PassageReference[];
    } & (
      | { readonly mapping: 'same_versification' }
      | { readonly mapping: 'verified_mapping'; readonly evidence: readonly string[] }
    )
  | {
      readonly status: 'unresolved';
      readonly reason: 'missing_content' | 'unknown_mapping' | 'ambiguous_mapping';
    };
