export interface Source {
  material_id: string; material_version_id: string; title: string; url: string;
  language: string; generation: string; track_id: string; transcript_sha256: string;
  distribution_permission: string; media_alignment: string;
}
export interface Material { revision: string; id: string; active: boolean; title: string; url: string; notes: string[]; source: Source; media: { kind: 'audio' | 'video'; size_bytes: number }[] }
export interface Hub { id: string; name: string; count: number; links?: { kind: string; url: string }[] }
export interface Catalog { materials: Material[]; people: Hub[]; books: { id: string; name: string }[] }
export interface Context {
  id: string; selector: [number, number]; title: string; summary: string;
  categories: string[]; resumes_context_id: string | null;
}
export interface Cue { ordinal: number; start_ms: number; end_ms: number; text: string }
export interface Mark {
  id: string; context_id: string; selector: [number, number]; kind: string;
  title: string; start_ms: number; end_ms: number;
}
export interface Position { chapter: number; verse: string | null }
export interface Target {
  id: string; scope: string; book_id: string; start: Position | null; end: Position | null;
  address_origin: string; certainty: string; versification_id: string | null; quoted_edition_id: string | null;
}
export interface Occurrence {
  id: string; mark_id: string; relation_kind: string; role: string; spoken_reference: string | null;
  target_mode: string; targets: Target[]; rationale: string; review_status: string;
}
export interface TimedOccurrence extends Occurrence { start_ms: number; end_ms: number; context_id: string }
export type Feedback = 'approved' | 'incorrect' | null;
export interface ContextPage {
  context: Context; cues: Cue[]; marks: Mark[]; occurrences: Occurrence[];
  feedback: { id: string; value: Feedback }[]; has_more: boolean;
}
export interface SearchHit {
  revision: string; material_id: string; material_title: string; url: string; context: Context;
  start_ms: number; end_ms: number; excerpt: string; reason: string;
  passage: { book: string; chapter: number | null; verse: string | null };
  metadata_excerpt: string | null;
}
export interface SearchPage { hits: SearchHit[]; has_more: boolean }
export interface SearchRequest {
  query: string; person: string; book: string;
  chapter: number | null; verse: string | null; category: string; page: number;
  revision: string;
}
export interface Timeline { cues: Cue[]; current: TimedOccurrence[]; next: TimedOccurrence[] }
export const emptySearch: SearchRequest = { query: '', person: '', book: '', chapter: null, verse: null, category: '', page: 0, revision: '' };

export function timeLabel(ms: number): string {
  const seconds = Math.floor(ms / 1000);
  return Math.floor(seconds / 60) + ':' + String(seconds % 60).padStart(2, '0');
}
export function targetLabel(target: Target): string {
  const start = target.start;
  if (!start) return target.book_id;
  const end = target.end;
  return target.book_id + ' ' + start.chapter + (start.verse ? ':' + start.verse : '') +
    (end && (end.chapter !== start.chapter || end.verse !== start.verse) ? '–' + end.chapter + (end.verse ? ':' + end.verse : '') : '');
}

/** Compara endereços descritivos; não estabelece equivalência de versificação. */
export function matchesAddress(target: Target, address: SearchHit['passage']): boolean {
  if (!address.book || target.book_id !== address.book) return false;
  const { start, end } = target;
  if (!address.chapter || !start || !end) return true;
  if (address.chapter < start.chapter || address.chapter > end.chapter) return false;
  if (!address.verse || !start.verse || !end.verse) return true;
  if ([address.verse, start.verse, end.verse].some(label => !/^\d+$/.test(label))) {
    return (address.chapter > start.chapter && address.chapter < end.chapter) ||
      (address.chapter === start.chapter && address.verse === start.verse) ||
      (address.chapter === end.chapter && address.verse === end.verse);
  }
  return (address.chapter > start.chapter || Number(address.verse) >= Number(start.verse)) &&
    (address.chapter < end.chapter || Number(address.verse) <= Number(end.verse));
}
