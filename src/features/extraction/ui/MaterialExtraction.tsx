import { useEffect, useId, useRef, useState } from 'react';
import type { ExtractionRequest, ExtractionSession, MaterialExtractor, Playlist } from '../application/ports/MaterialExtractor';
import './MaterialExtraction.css';

type Phase = 'connecting' | 'idle' | 'working' | 'playlist' | 'prepared' | 'downloading' | 'cancelling' | 'closed';
function message(error: unknown): string { return error instanceof Error ? error.message : String(error); }

export function MaterialExtraction({ extractor }: { extractor: MaterialExtractor }) {
  const id = useId();
  const [destinationName, setDestinationName] = useState('');
  const session = useRef<ExtractionSession | null>(null);
  const [phase, setPhase] = useState<Phase>('connecting');
  const [links, setLinks] = useState(''), [destination, setDestination] = useState('');
  const [audioOptions, setAudioOptions] = useState<string[]>([]), [videoOptions, setVideoOptions] = useState<string[]>([]);
  const [audio, setAudio] = useState('MP3 192 kbps'), [video, setVideo] = useState('Até 720p');
  const [expand, setExpand] = useState(true);
  const [status, setStatus] = useState('Preparando o extrator…'), [error, setError] = useState('');
  const [log, setLog] = useState<string[]>([]), [progress, setProgress] = useState<number | null>(null);
  const [summary, setSummary] = useState(''), [playlist, setPlaylist] = useState<Playlist | null>(null), [selected, setSelected] = useState<string[]>([]);
  useEffect(() => {
    let disposed = false;
    const opened = extractor.open(event => {
      if (disposed) return;
      switch (event.event) {
        case 'ready': setDestination(event.value.destination); setAudioOptions(event.value.audio); setVideoOptions(event.value.video); setPhase('idle'); setStatus('Cole os links e consulte os formatos antes de baixar.'); break;
        case 'status': setStatus(event.value); break;
        case 'log': setLog(lines => [...lines.slice(-199), event.value]); break;
        case 'progress': setProgress(event.value); break;
        case 'playlist': setPlaylist(event.value); setSelected(event.value.entries.map(e => e.id)); setPhase('playlist'); setStatus('Selecione os vídeos da playlist.'); break;
        case 'prepared': setSummary(event.value); setPlaylist(null); setPhase('prepared'); setStatus('Confira os formatos e o espaço antes de baixar.'); break;
        case 'complete': {
          const v = event.value;
          setPhase('idle'); setProgress(null); setStatus(`${v.complete} completo(s), ${v.partial} parcial(is), ${v.failed} falha(s), ${v.not_started} não iniciado(s). Arquivos finalizados preservados no destino.`);
          if (v.rate_limited) setError('Lote interrompido por HTTP 429. Aguarde antes de tentar novamente; os arquivos prontos foram preservados.');
          break;
        }
        case 'cancelled': setPhase('idle'); setPlaylist(null); setProgress(null); setStatus(event.value); break;
        case 'error': setError(event.value); setPlaylist(null); setProgress(null); setPhase('idle'); setStatus('A operação não foi concluída.'); break;
        case 'closed': setPhase('closed'); setStatus(event.value); break;
      }
    });
    void opened.then(value => { if (disposed) void value.close(); else session.current = value; }).catch(e => { if (!disposed) { setPhase('closed'); setError(message(e)); } });
    return () => { disposed = true; session.current = null; void opened.then(value => value.close()).catch(() => {}); };
  // A sessão pertence à aba; mudar os campos não deve reiniciá-la.
  }, [extractor]);
  useEffect(() => {
    if (!extractor.folderSelectionOnly || !extractor.describeFolder || !destination) return;
    let disposed = false;
    void extractor.describeFolder(destination).then(name => {
      if (!disposed) setDestinationName(name);
    }).catch(() => {
      if (!disposed) { setDestination(''); setDestinationName(''); }
    });
    return () => { disposed = true; };
  }, [destination, extractor]);
  const locked = phase !== 'idle';
  const busy = ['working', 'downloading', 'playlist', 'prepared', 'cancelling'].includes(phase);
  async function request(value: ExtractionRequest, next: Phase) {
    setError(''); setPhase(next);
    if (value.action === 'prepare') { setSummary(''); setProgress(null); setLog([]); }
    try {
      if (!session.current) throw new Error('Sessão indisponível. Feche e reabra a aba.');
      await session.current.request(value);
    } catch (e) { setPhase('idle'); setError(message(e)); }
  }
  async function pickFolder() {
    try { const path = await extractor.pickFolder(); if (path !== null) setDestination(path); }
    catch (e) { setError(message(e)); }
  }
  return <section className="material-extraction" aria-label="Extração de materiais">
    <header><span className="eyebrow">YouTube · requer internet</span><h1>Baixar mídia</h1>
      <p>Obtenha áudio, vídeo e transcrições dos links do YouTube. Cada execução preserva os arquivos anteriores em uma nova revisão.</p></header>
    <form onSubmit={e => { e.preventDefault(); void request({ action: 'prepare', links, destination, expand_playlists: expand, options: { audio, video, subtitles: true } }, 'working'); }}>
      <fieldset disabled={locked}><legend>Fonte e formatos</legend>
        <label>Links de vídeos ou playlists<textarea required maxLength={100000} rows={4} value={links} onChange={e => setLinks(e.target.value)} placeholder="Cole um ou vários links do YouTube" /></label>
        <label className="extraction-check"><input type="checkbox" checked={expand} onChange={e => setExpand(e.target.checked)} />Selecionar a playlist quando o link de vídeo incluir uma lista</label>
        <div className="extraction-columns"><label>Áudio<select value={audio} onChange={e => setAudio(e.target.value)}>{audioOptions.map(v => <option key={v}>{v}</option>)}</select></label>
          <label>Vídeo<select value={video} onChange={e => setVideo(e.target.value)}>{videoOptions.map(v => <option key={v}>{v}</option>)}</select></label></div>
        <p className="extraction-note">O vídeo inclui áudio e ocupa espaço adicional. Aumentar o bitrate do MP3 não recupera qualidade da fonte.</p>
        <p className="extraction-note">Legendas VTT em Português (Brasil) incluídas quando disponíveis, com faixas publicadas e automáticas em pastas separadas.</p>
        <div className="extraction-field"><label htmlFor={id + 'destination'}>Pasta de destino</label><div className="extraction-path"><input id={id + 'destination'} required readOnly={extractor.folderSelectionOnly} value={extractor.folderSelectionOnly ? destinationName : destination} placeholder={extractor.folderSelectionOnly ? 'Escolha uma pasta no celular' : undefined} onChange={e => setDestination(e.target.value)} /><button type="button" onClick={() => void pickFolder()}>Escolher pasta…</button></div></div>
        {extractor.folderSelectionOnly && <p className="extraction-note">Escolha ou crie uma subpasta em Downloads ou Documentos. O aplicativo mantém uma cópia local para reprodução e processamento offline; reserve espaço para as duas cópias.</p>}
        <button className="primary" type="submit">Consultar links e formatos</button>
      </fieldset>
    </form>
    {playlist && phase === 'playlist' && <section className="extraction-selection" aria-label="Selecionar vídeos da playlist"><h2>{playlist.title}</h2>
      <p>{selected.length} de {playlist.entries.length} vídeos selecionados</p>
      <div className="extraction-actions"><button type="button" onClick={() => setSelected(playlist.entries.map(e => e.id))}>Selecionar todos</button><button type="button" onClick={() => setSelected([])}>Desmarcar todos</button></div>
      <div className="extraction-entries">{playlist.entries.map((e, i) => <label className="extraction-check" key={e.id + i}><input type="checkbox" checked={selected.includes(e.id)} onChange={event => setSelected(ids => event.target.checked ? [...ids, e.id] : ids.filter(id => id !== e.id))} />{e.index}. {e.title}</label>)}</div>
      <button type="button" className="primary" onClick={() => { setPlaylist(null); void request({ action: 'select', ids: selected }, 'working'); }}>Continuar com seleção</button></section>}
    {summary && <section className="extraction-summary" aria-label="Conferir obtenção e espaço"><h2>Conferir obtenção e espaço</h2><pre>{summary}</pre>
      {phase === 'prepared' && <button type="button" className="primary" onClick={() => void request({ action: 'download' }, 'downloading')}>Baixar arquivos</button>}</section>}
    <section className="extraction-status"><p role="status">{status}</p>{error && <p role="alert" className="extraction-error">{error}</p>}
      {progress !== null && phase === 'downloading' && <label>Progresso do arquivo <progress max={100} value={progress} /> {Math.round(progress)}%</label>}
      {busy && <button type="button" disabled={phase === 'cancelling'} onClick={() => void request({ action: 'cancel' }, 'cancelling')}>{phase === 'cancelling' ? 'Cancelando…' : 'Cancelar operação'}</button>}
      {!!log.length && <details><summary>Log da operação ({log.length} registros recentes)</summary><pre>{log.join('\n')}</pre></details>}
    </section>
    <p className="extraction-note">Para reproduzir ou fazer cortes, abra a pasta da gravação na aba Materiais. Fechar esta aba ou o aplicativo cancela a operação; os arquivos finalizados permanecem no destino.</p>
  </section>;
}
