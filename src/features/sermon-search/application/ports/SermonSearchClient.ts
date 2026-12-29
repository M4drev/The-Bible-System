import type { RagBridgeEvent, RagBridgeRequest } from '../../domain/contracts';

export interface SermonSearchSession {
  request(request: RagBridgeRequest): Promise<void>;
  close(): Promise<void>;
}

export interface SermonSearchClient {
  open(receive: (event: RagBridgeEvent) => void): Promise<SermonSearchSession>;
  pickFolder(): Promise<string | null>;
}
