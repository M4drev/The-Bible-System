import { Channel, invoke, isTauri } from '@tauri-apps/api/core';
import type { ExtractionEvent, MaterialExtractor } from '@/features/extraction/application/ports/MaterialExtractor';

function object(x: unknown): x is Record<string, unknown> { return typeof x === 'object' && x !== null && !Array.isArray(x); }
function strings(x: unknown): x is string[] { return Array.isArray(x) && x.every(v => typeof v === 'string'); }
function count(x: unknown): x is number { return typeof x === 'number' && Number.isSafeInteger(x) && x >= 0; }
function event(x: unknown): x is ExtractionEvent {
  if (!object(x)) return false;
  const v = x.value;
  switch (x.event) {
    case 'ready': return object(v) && typeof v.destination === 'string' && strings(v.audio) && strings(v.video);
    case 'playlist': return object(v) && typeof v.title === 'string' && Array.isArray(v.entries) && v.entries.every(e => object(e) && typeof e.id === 'string' && /^[\w-]{11}$/.test(e.id) && typeof e.title === 'string' && count(e.index));
    case 'prepared': case 'error': case 'closed': case 'cancelled': case 'log': case 'status': return typeof v === 'string';
    case 'progress': return typeof v === 'number' && Number.isFinite(v) && v >= 0 && v <= 100;
    case 'complete': return object(v) && ['complete', 'partial', 'failed', 'not_started'].every(k => count(v[k])) && typeof v.rate_limited === 'boolean';
    default: return false;
  }
}
export const tauriMaterialExtractor: MaterialExtractor = {
  folderSelectionOnly: /Android/i.test(navigator.userAgent),
  async describeFolder(path) {
    const result: unknown = await invoke('extraction_folder_label', { path });
    if (typeof result !== 'string') throw new Error('Nome de pasta inválido.');
    return result;
  },
  async open(receive) {
    if (!isTauri()) throw new Error('Abra o aplicativo Tauri para extrair materiais.');
    const events = new Channel<unknown>();
    events.onmessage = value => {
      if (event(value)) receive(value);
      else receive({ event: 'error', value: 'O extrator retornou dados inválidos. Feche e reabra a aba.' });
    };
    const id: unknown = await invoke('extraction_open', { events });
    if (!count(id)) throw new Error('Sessão de extração inválida.');
    return {
      async request(request) { await invoke('extraction_request', { id, request }); },
      async close() { events.onmessage = () => {}; await invoke('extraction_close', { id }); },
    };
  },
  async pickFolder() {
    const result: unknown = await invoke('extraction_pick_folder');
    if (result !== null && typeof result !== 'string') throw new Error('Destino local inválido.');
    return result;
  },
};
