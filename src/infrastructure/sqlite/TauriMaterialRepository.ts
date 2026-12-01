import { invoke, isTauri } from '@tauri-apps/api/core';
import type { MaterialRepository } from '@/features/materials/application/ports/MaterialRepository';
import type { Catalog, Context, ContextPage, Cue, Feedback, Hub, Mark, Material, Occurrence, Position, SearchHit, SearchPage, Source, Target, Timeline, TimedOccurrence } from '@/features/materials/domain/material';

type ObjectValue = Record<string, unknown>;
function object(x: unknown): x is ObjectValue { return typeof x === 'object' && x !== null && !Array.isArray(x); }
function string(x: unknown): x is string { return typeof x === 'string'; }
function number(x: unknown): x is number { return typeof x === 'number' && Number.isSafeInteger(x) && x >= 0; }
function nullable<T>(x: unknown, valid: (v: unknown) => v is T): x is T | null { return x === null || valid(x); }
function array<T>(x: unknown, valid: (v: unknown) => v is T): x is T[] { return Array.isArray(x) && x.every(valid); }
function strings(x: ObjectValue, ...keys: string[]): boolean { return keys.every(k => string(x[k])); }
function selector(x: unknown): x is [number, number] { return Array.isArray(x) && x.length === 2 && number(x[0]) && x[0] > 0 && number(x[1]) && x[1] >= x[0]; }
function source(x: unknown): x is Source { return object(x) && strings(x, 'material_id', 'material_version_id', 'title', 'url', 'language', 'generation', 'track_id', 'transcript_sha256', 'distribution_permission', 'media_alignment'); }
function material(x: unknown): x is Material { return object(x) && strings(x, 'revision', 'id', 'title', 'url') && typeof x.active === 'boolean' && array(x.notes, string) && source(x.source) && array(x.media, (m): m is Material['media'][number] => object(m) && (m.kind === 'audio' || m.kind === 'video') && number(m.size_bytes)); }
function hub(x: unknown): x is Hub { return object(x) && strings(x, 'id', 'name') && number(x.count) && (x.links === undefined || array(x.links, (v): v is { kind: string; url: string } => object(v) && strings(v, 'kind', 'url'))); }
function catalog(x: unknown): x is Catalog { return object(x) && array(x.materials, material) && array(x.people, hub) && array(x.books, (b): b is Catalog['books'][number] => object(b) && strings(b, 'id', 'name')); }
function context(x: unknown): x is Context { return object(x) && strings(x, 'id', 'title', 'summary') && selector(x.selector) && array(x.categories, string) && nullable(x.resumes_context_id, string); }
function cue(x: unknown): x is Cue { return object(x) && number(x.ordinal) && number(x.start_ms) && number(x.end_ms) && x.end_ms > x.start_ms && string(x.text); }
function mark(x: unknown): x is Mark { return object(x) && strings(x, 'id', 'context_id', 'kind', 'title') && selector(x.selector) && number(x.start_ms) && number(x.end_ms); }
function position(x: unknown): x is Position { return object(x) && number(x.chapter) && x.chapter > 0 && nullable(x.verse, string); }
function target(x: unknown): x is Target { return object(x) && strings(x, 'id', 'scope', 'book_id', 'address_origin', 'certainty') && nullable(x.start, position) && nullable(x.end, position) && nullable(x.versification_id, string) && nullable(x.quoted_edition_id, string); }
function occurrence(x: unknown): x is Occurrence { return object(x) && strings(x, 'id', 'mark_id', 'relation_kind', 'role', 'target_mode', 'rationale', 'review_status') && nullable(x.spoken_reference, string) && array(x.targets, target); }
function timedOccurrence(x: unknown): x is TimedOccurrence { return occurrence(x) && object(x) && number(x.start_ms) && number(x.end_ms) && string(x.context_id); }
function feedback(x: unknown): x is Feedback { return x === null || x === 'approved' || x === 'incorrect'; }
function contextPage(x: unknown): x is ContextPage { return object(x) && context(x.context) && array(x.cues, cue) && array(x.marks, mark) && array(x.occurrences, occurrence) && typeof x.has_more === 'boolean' && array(x.feedback, (v): v is ContextPage['feedback'][number] => object(v) && string(v.id) && feedback(v.value)); }
function hit(x: unknown): x is SearchHit { return object(x) && strings(x, 'revision', 'material_id', 'material_title', 'url', 'excerpt', 'reason') && context(x.context) && number(x.start_ms) && number(x.end_ms) && nullable(x.metadata_excerpt,string) && object(x.passage) && string(x.passage.book) && nullable(x.passage.chapter, number) && nullable(x.passage.verse, string); }
function searchPage(x: unknown): x is SearchPage { return object(x) && array(x.hits, hit) && typeof x.has_more === 'boolean'; }
function timeline(x: unknown): x is Timeline { return object(x) && array(x.cues, cue) && array(x.current, timedOccurrence) && array(x.next, timedOccurrence); }
async function request<T>(command: string, args: ObjectValue, valid: (x: unknown) => x is T): Promise<T> {
  if (!isTauri()) throw new Error('Abra o aplicativo Tauri para consultar os materiais offline.');
  const value: unknown = await invoke(command, args);
  if (!valid(value)) throw new Error('Os materiais locais retornaram dados inválidos.');
  return value;
}
export const tauriMaterialRepository: MaterialRepository = {
  open: () => request('open_material_library', {}, catalog),
  search: (search) => request('search_materials', { request: search }, searchPage),
  context: (revision, id, page) => request('material_context', { revision, id, page }, contextPage),
  timeline: (revision, time) => request('material_timeline', { revision, time }, timeline),
  async feedback(revision, target, value) { await invoke('save_material_feedback', { revision, target, value }); },
  async media(revision, kind) { return request('material_media', { revision, kind }, string); },
  async closeMedia(url) { await invoke('close_material_media', { url }); },
};
