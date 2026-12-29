import { Channel, invoke, isTauri } from '@tauri-apps/api/core';
import type { SermonSearchClient } from '@/features/sermon-search/application/ports/SermonSearchClient';
import { validateRagBridgeEvent } from '@/features/sermon-search/domain/contracts';

function isSessionId(value: unknown): value is number {
  return typeof value === 'number' && Number.isSafeInteger(value) && value >= 0;
}

export const tauriSermonSearchClient: SermonSearchClient = {
  async open(receive) {
    if (!isTauri()) {
      throw new Error('Abra o aplicativo desktop Tauri para indexar e buscar pregações.');
    }
    const events = new Channel<unknown>();
    events.onmessage = (raw) => {
      if (validateRagBridgeEvent(raw)) {
        receive(raw);
      } else {
        receive({
          event: 'error',
          value: 'O serviço de busca retornou um evento inválido. Feche e reabra a aba.',
        });
      }
    };
    const id: unknown = await invoke('rag_open', { events });
    if (!isSessionId(id)) {
      throw new Error('Sessão de busca em pregações inválida.');
    }
    return {
      async request(request) {
        await invoke('rag_request', { id, request });
      },
      async close() {
        events.onmessage = () => {};
        await invoke('rag_close', { id });
      },
    };
  },
  async pickFolder() {
    const result: unknown = await invoke('rag_pick_folder');
    if (result !== null && typeof result !== 'string') {
      throw new Error('Pasta local selecionada inválida.');
    }
    return result;
  },
};
