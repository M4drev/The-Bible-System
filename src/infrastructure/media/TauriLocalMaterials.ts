import { Channel, invoke } from '@tauri-apps/api/core';
import type { Caption, ClipCredits, ClipLayout, LocalMaterial, LocalMaterials } from '@/features/clips/application/LocalMaterials';

function natural(v: unknown): v is number { return typeof v === 'number' && Number.isSafeInteger(v) && v >= 0; }
function stream(v: unknown) { return v === null || typeof v === 'string' && /^http:\/\/127\.0\.0\.1:\d+\/[0-9a-f]{64}$/.test(v); }
function layout(v: unknown): v is ClipLayout {
  return !!v && typeof v === 'object' &&
    'caption_bottom' in v && natural(v.caption_bottom) && v.caption_bottom < 1280 &&
    'caption_size' in v && natural(v.caption_size) && v.caption_size > 0 &&
    'caption_margin' in v && natural(v.caption_margin) && v.caption_margin < 360 &&
    'video_width' in v && natural(v.video_width) && v.video_width > 0 && v.video_width <= 720 &&
    'video_height' in v && natural(v.video_height) && v.video_height > 0 && v.video_height <= 1280;
}
function credits(v: unknown): v is ClipCredits {
  return !!v && typeof v === 'object' && 'title' in v && typeof v.title === 'string' &&
    'has_thumbnail' in v && typeof v.has_thumbnail === 'boolean';
}
function material(v: unknown): v is LocalMaterial {
  if (!v || typeof v !== 'object') return false;
  return 'id' in v && natural(v.id) && 'name' in v && typeof v.name === 'string' &&
    'video' in v && stream(v.video) && 'audio' in v && stream(v.audio) &&
    'embedded_audio' in v && typeof v.embedded_audio === 'boolean' && 'duration' in v && natural(v.duration) &&
    'tracks' in v && Array.isArray(v.tracks) && v.tracks.every(t => typeof t === 'string') &&
    'layout' in v && 'credits' in v && (v.video === null ?
      v.layout === null && v.credits === null : layout(v.layout) && credits(v.credits));
}
export const tauriLocalMaterials: LocalMaterials = {
  ...(/Android/i.test(navigator.userAgent) ? { cancelOpen: (): Promise<void> => invoke('clip_cancel_open') } : {}),
  async open(onProgress) {
    const events = new Channel<unknown>();
    events.onmessage = value => {
      if (value && typeof value === 'object' && 'message' in value && typeof value.message === 'string') onProgress?.(value.message);
    };
    const v: unknown = await invoke('clip_open', { events });
    if (v === null || material(v)) return v;
    throw new Error('Resposta inválida ao abrir a pasta.');
  },
  async openIndexedVideo(videoId) {
    const v: unknown = await invoke('clip_open_indexed_video', { videoId });
    if (material(v)) return v;
    throw new Error('Resposta inválida ao abrir a gravação citada.');
  },
  async captions(id, track) {
    const v: unknown = await invoke('clip_captions', { id, track });
    if (Array.isArray(v) && v.every((c, i): c is Caption => Array.isArray(c) && c.length === 3 && natural(c[0]) &&
      natural(c[1]) && c[0] < c[1] && typeof c[2] === 'string' && (!i || c[0] >= v[i-1][1]))) return v;
    throw new Error('A legenda contém intervalos inválidos.');
  },
  async frame(id, anchor) {
    const result: unknown = await invoke('clip_frame', { id, anchor });
    if (typeof result === 'string' && result.startsWith('data:image/png;base64,') &&
      result.length < 2 * 1024 * 1024) return result;
    throw new Error('Imagem de prévia inválida.');
  },
  async outro(outro) {
    const result: unknown = await invoke('clip_outro', { outro });
    if (typeof result === 'string' && result.startsWith('data:image/png;base64,') &&
      result.length < 12 * 1024 * 1024) return result;
    throw new Error('Imagem de encerramento inválida.');
  },
  async render(id, track, start, end, anchor, outro, captionPosition, captionScale, onProgress) {
    const events = new Channel<unknown>();
    events.onmessage = event => {
      if (event && typeof event === 'object' && 'percent' in event && natural(event.percent) && event.percent <= 99 &&
        'remainingSeconds' in event && (event.remainingSeconds === null || natural(event.remainingSeconds))) {
        onProgress({ percent: event.percent, remainingSeconds: event.remainingSeconds });
      }
    };
    const result: unknown = await invoke('clip_render', { id, track, options: { start, end, anchor, outro, captionPosition, captionScale }, events });
    if (typeof result !== 'string') throw new Error('Destino de exportação inválido.');
    return result;
  },
  showExports: id => invoke('clip_show_exports', { id }),
  cancel: id => invoke('clip_cancel', { id }),
  close: id => invoke('clip_close', { id }),
};
