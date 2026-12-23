import { createRoot } from 'react-dom/client';
import { ClipStudio } from '../../src/features/clips/ui/ClipStudio';
import type { Caption, LocalMaterials } from '../../src/features/clips/application/LocalMaterials';
import '../../src/shared/styles/tokens.css';
import '../../src/app/styles.css';
import './styles.css';

const asset = (path: string) => new URL(path, document.baseURI).href;
const unavailable = async (): Promise<never> => { throw new Error('Esta demonstração testa somente a reprodução.'); };
let nextId = 0;
const videoUrls = new Map<number, string>();
const service: LocalMaterials = {
  open: async () => {
    const response = await fetch(asset('sample.mp4'));
    if (!response.ok) throw new Error('O vídeo demonstrativo não carregou.');
    const id = ++nextId, video = URL.createObjectURL(await response.blob());
    videoUrls.set(id, video);
    return { id, name: 'Vídeo demonstrativo', video, audio: null,
      duration: 30000, embedded_audio: true, tracks: ['Legenda de demonstração'],
      layout: { video_width: 720, video_height: 405, caption_size: 26, caption_bottom: 458, caption_margin: 58 },
      credits: { title: 'Vídeo sintético de teste', has_thumbnail: false } };
  },
  captions: async () => {
    const response = await fetch(asset('captions.json'));
    if (!response.ok) throw new Error('A legenda de demonstração não carregou.');
    const data: unknown = await response.json();
    if (!Array.isArray(data) || !data.every((cue): cue is Caption => Array.isArray(cue) && cue.length === 3 &&
      typeof cue[0] === 'number' && typeof cue[1] === 'number' && cue[0] >= 0 && cue[0] < cue[1] && typeof cue[2] === 'string')) {
      throw new Error('Legenda de demonstração inválida.');
    }
    return data;
  },
  frame: unavailable, outro: unavailable, render: unavailable, showExports: unavailable,
  cancel: async () => {},
  close: async id => { const url = videoUrls.get(id); if (url) URL.revokeObjectURL(url); videoUrls.delete(id); },
};

createRoot(document.getElementById('root')!).render(<main className="mobile-player-test">
  <p className="test-notice">Teste do player · vídeo e legendas de demonstração</p>
  <ClipStudio service={service} allowClips={false} />
</main>);
