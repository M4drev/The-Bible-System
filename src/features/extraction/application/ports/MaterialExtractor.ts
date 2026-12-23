export interface Playlist { title: string; entries: { id: string; title: string; index: number }[] }
export type ExtractionEvent =
  | { event: 'ready'; value: { destination: string; audio: string[]; video: string[] } }
  | { event: 'playlist'; value: Playlist }
  | { event: 'prepared' | 'error' | 'closed' | 'cancelled' | 'log' | 'status'; value: string }
  | { event: 'progress'; value: number }
  | { event: 'complete'; value: { complete: number; partial: number; failed: number; not_started: number; rate_limited: boolean } };
export type ExtractionRequest =
  | { action: 'prepare'; links: string; destination: string; expand_playlists: boolean; options: { audio: string; video: string; subtitles: boolean } }
  | { action: 'select'; ids: string[] }
  | { action: 'download' | 'cancel' };
export interface ExtractionSession { request(value: ExtractionRequest): Promise<void>; close(): Promise<void> }
export interface MaterialExtractor {
  readonly folderSelectionOnly?: boolean;
  describeFolder?(path: string): Promise<string>;
  open(receive: (event: ExtractionEvent) => void): Promise<ExtractionSession>;
  pickFolder(): Promise<string | null>;
}
