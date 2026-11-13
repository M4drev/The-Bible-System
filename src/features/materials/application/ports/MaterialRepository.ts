import type { Catalog, ContextPage, Feedback, SearchPage, SearchRequest, Timeline } from '../../domain/material';

export interface MaterialRepository {
  open(): Promise<Catalog>;
  search(request: SearchRequest): Promise<SearchPage>;
  context(revision: string, id: string, page: number): Promise<ContextPage>;
  timeline(revision: string, time: number): Promise<Timeline>;
  feedback(revision: string, target: string, value: Feedback): Promise<void>;
  media(revision: string, kind: 'audio' | 'video'): Promise<string>;
  closeMedia(url: string): Promise<void>;
}
