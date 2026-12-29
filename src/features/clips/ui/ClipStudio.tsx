import { useCallback, useEffect, useRef, useState } from 'react';
import type { CSSProperties, KeyboardEvent, PointerEvent } from 'react';
import { formatPlayerTime, parsePlayerTime } from '../application/playerTime';
import type { Caption, ClipJumpRequest, ClipOutro, ClipProgress, LocalMaterial, LocalMaterials } from '../application/LocalMaterials';
import { MAX_ANCHOR } from '../application/LocalMaterials';
import { PlayerControls } from './PlayerControls';
import './ClipStudio.css';

interface ActiveJumpSpan {
  readonly requestId: number;
  readonly startSec: number;
  readonly endSec: number;
  readonly videoTitle: string;
}

export function ClipStudio({ service, allowClips = true, jumpRequest }: {
  service: LocalMaterials;
  allowClips?: boolean;
  jumpRequest?: ClipJumpRequest;
}) {
  const [loadedEntry, setLoadedEntry] = useState<{ material: LocalMaterial; videoId: string | null } | null>(null);
  const [opening, setOpening] = useState(false), [busy, setBusy] = useState(false), [error, setError] = useState('');
  const [openingStatus, setOpeningStatus] = useState('Escolha a pasta do material…');
  const current = useRef<LocalMaterial | null>(null), mounted = useRef(false);
  const loadedVideoId = useRef<string | null>(null), handledJumpId = useRef(0);
  const material = loadedEntry?.material ?? null;
  const jumpSpan: ActiveJumpSpan | null =
    jumpRequest && loadedEntry?.videoId === jumpRequest.videoId
      ? {
          requestId: jumpRequest.requestId,
          startSec: jumpRequest.startSec,
          endSec: jumpRequest.endSec,
          videoTitle: jumpRequest.videoTitle,
        }
      : null;

  useEffect(() => {
    mounted.current = true;
    return () => { mounted.current = false; if (current.current) void service.close(current.current.id); };
  }, [service]);

  useEffect(() => {
    if (!jumpRequest || jumpRequest.requestId === handledJumpId.current) return;
    handledJumpId.current = jumpRequest.requestId;
    if (loadedVideoId.current === jumpRequest.videoId && current.current !== null) {
      return;
    }
    let cancelled = false;
    void (async () => {
      await Promise.resolve();
      if (!mounted.current || cancelled) return;
      if (!service.openIndexedVideo) {
        setError('A abertura automática de trechos citados não está disponível neste ambiente.');
        return;
      }
      setOpening(true);
      setError('');
      setOpeningStatus(`Abrindo gravação citada: ${jumpRequest.videoTitle}…`);
      try {
        const next = await service.openIndexedVideo(jumpRequest.videoId);
        if (!mounted.current || cancelled) {
          await service.close(next.id);
          return;
        }
        const prior = current.current;
        current.current = next;
        loadedVideoId.current = jumpRequest.videoId;
        setLoadedEntry({ material: next, videoId: jumpRequest.videoId });
        if (prior) await service.close(prior.id);
      } catch (e) {
        if (mounted.current && !cancelled) setError(String(e));
      } finally {
        if (mounted.current && !cancelled) setOpening(false);
      }
    })();
    return () => { cancelled = true; };
  }, [jumpRequest, service]);

  async function open() {
    setOpening(true); setError(''); setOpeningStatus('Escolha a pasta do material…');
    try {
      const next = await service.open(message => { if (mounted.current) setOpeningStatus(message); });
      if (!next) return;
      if (!mounted.current) { await service.close(next.id); return; }
      const prior = current.current;
      current.current = next;
      loadedVideoId.current = null;
      setLoadedEntry({ material: next, videoId: null });
      if (prior) await service.close(prior.id);
    } catch (e) { setError(String(e)); }
    finally { setOpening(false); }
  }
  return <section className="clip-studio">
    <header><h1>Materiais</h1><button type="button" className="primary" disabled={busy || opening} onClick={() => void open()}>{opening ? 'Abrindo…' : 'Abrir pasta…'}</button></header>
    {opening && <p role="status">{openingStatus} {service.cancelOpen && <button type="button" onClick={() => void service.cancelOpen?.().catch(e => setError(String(e)))}>Cancelar abertura</button>}</p>}
    {error && <p role="alert">{error}</p>}
    {material ? <Editor key={material.id} material={material} service={service} onBusy={setBusy} allowClips={allowClips} jumpSpan={jumpSpan} /> :
      <p>Abra a pasta que contém o vídeo, o áudio e a legenda VTT. Os arquivos podem estar em subpastas.</p>}
  </section>;
}

function Editor({ material, service, onBusy, allowClips, jumpSpan }: {
  material: LocalMaterial;
  service: LocalMaterials;
  onBusy(value: boolean): void;
  allowClips: boolean;
  jumpSpan: ActiveJumpSpan | null;
}) {
  const player = useRef<HTMLVideoElement>(null), sidecar = useRef<HTMLAudioElement>(null);
  const mediaShell = useRef<HTMLDivElement>(null);
  const [fullscreen, setFullscreen] = useState(false);
  const [captionsVisible, setCaptionsVisible] = useState(true);
  const [captionScale, setCaptionScale] = useState(100);
  const [volume, setVolume] = useState(1), [muted, setMuted] = useState(false);
  const [audioOnly, setAudioOnly] = useState(!material.video);
  const [position, setPosition] = useState({ x: 50, y: material.layout ? Math.max(5, 100 - 2000 / material.layout.video_height) : 85 });
  const [clock, setClock] = useState({ time: 0, duration: material.duration / 1000, aspect: material.layout ? material.layout.video_width / material.layout.video_height : 16 / 9 });
  const [track, setTrack] = useState(0);
  const [loaded, setLoaded] = useState<{ track: number; cues: Caption[] } | null>(null);
  const [trackError, setTrackError] = useState(''), [result, setResult] = useState(''), [error, setError] = useState('');
  const [start, setStart] = useState('00:00.000'), [end, setEnd] = useState('');
  const [busy, setBusy] = useState(false);
  const [progress, setProgress] = useState<ClipProgress | null>(null);
  const [cancelling, setCancelling] = useState(false);
  const [editing, setEditing] = useState(allowClips);
  const [transition, setTransition] = useState('random');
  const [phrase, setPhrase] = useState('random');
  const [selection, setSelection] = useState<ClipOutro>(() => randomOutro());
  const resolvedOutro: ClipOutro = {
    transition: transitions.find(item => item.id === transition)?.id ?? selection.transition,
    phrase: phrase === 'random' ? selection.phrase : Number(phrase),
    verse: 0,
  };
  const [ending, setEnding] = useState(false);
  const endingRef = useRef(false);
  const [anchor, setAnchor] = useState('');
  const [preparingPreview, setPreparingPreview] = useState(false);
  const [preview, setPreview] = useState<{ start: number; end: number; background: string; outro: string; selection: ClipOutro } | null>(null);
  const [playing, setPlaying] = useState(false);
  const [forwardPulse, setForwardPulse] = useState(0);
  const beforePreview = useRef<{ time: number; playing: boolean } | null>(null);
  const previewCaption = useRef<HTMLSpanElement>(null);
  const dragOffset = useRef({ x: 0, y: 0 });
  const previewPlaybackButton = useRef<HTMLButtonElement>(null);
  const textTrack = useRef<TextTrack | null>(null);
  const [seenJumpId, setSeenJumpId] = useState(0);
  if (jumpSpan && jumpSpan.requestId !== seenJumpId) {
    setSeenJumpId(jumpSpan.requestId);
    const startMs = Math.max(0, Math.round(jumpSpan.startSec * 1000));
    const rawEndMs = Math.max(startMs + 500, Math.round(jumpSpan.endSec * 1000));
    const clampedEndMs = material.duration > startMs ? Math.min(rawEndMs, material.duration) : rawEndMs;
    setStart(formatPlayerTime(startMs));
    setEnd(formatPlayerTime(clampedEndMs));
    setPreview(null);
    setEnding(false);
  }
  const appliedJumpRef = useRef(0);
  const syncMediaToJump = useCallback(() => {
    const media = player.current;
    if (!jumpSpan || !media || media.readyState < 1 || appliedJumpRef.current === jumpSpan.requestId) return;
    appliedJumpRef.current = jumpSpan.requestId;
    endingRef.current = false;
    beforePreview.current = null;
    const maxDurationSec = Number.isFinite(media.duration) && media.duration > 0
      ? media.duration
      : material.duration / 1000;
    const targetSec = maxDurationSec > 0
      ? Math.min(Math.max(0, jumpSpan.startSec), Math.max(0, maxDurationSec - 0.001))
      : Math.max(0, jumpSpan.startSec);
    media.currentTime = targetSec;
    if (sidecar.current && Math.abs(sidecar.current.currentTime - targetSec) > .15) {
      sidecar.current.currentTime = targetSec;
    }
  }, [jumpSpan, material.duration]);
  useEffect(() => {
    syncMediaToJump();
  }, [syncMediaToJump]);
  useEffect(() => {
    for (const media of [player.current, sidecar.current]) {
      if (!media) continue;
      if (media.muted !== muted) media.muted = muted;
      if (Math.abs(media.volume - volume) > .001) media.volume = volume;
    }
  }, [volume, muted]);
  useEffect(() => {
    const update = () => setFullscreen(document.fullscreenElement === mediaShell.current);
    document.addEventListener('fullscreenchange', update);
    return () => { document.removeEventListener('fullscreenchange', update); };
  }, []);
  useEffect(() => {
    if (!material.tracks.length) return;
    let active = true;
    void service.captions(material.id, track).then(cues => {
      if (active) setLoaded({ track, cues });
    }).catch(e => { if (active) setTrackError(String(e)); });
    return () => { active = false; };
  }, [material, service, track]);
  useEffect(() => {
    if (!player.current || loaded?.track !== track) return;
    const target = textTrack.current ?? player.current.addTextTrack('captions', 'Legenda do material');
    textTrack.current = target;
    target.mode = 'hidden';
    for (const [left, right, text] of loaded.cues) {
      const escaped = text.replaceAll('&', '&amp;').replaceAll('<', '&lt;');
      target.addCue(new VTTCue(left / 1000, right / 1000, escaped));
    }
    return () => { while (target.cues?.length) target.removeCue(target.cues[0]!); };
  }, [loaded, track]);
  useEffect(() => {
    const target = textTrack.current;
    const overlay = previewCaption.current;
    if (!target || !overlay) return;
    const updateCaption = () => {
      const active = target.activeCues?.[0];
      overlay.textContent = active instanceof VTTCue ? active.getCueAsHTML().textContent : '';
    };
    target.mode = 'hidden';
    target.addEventListener('cuechange', updateCaption);
    updateCaption();
    return () => {
      target.removeEventListener('cuechange', updateCaption);
      target.mode = 'hidden';
    };
  }, [loaded, track, preview]);
  useEffect(() => {
    const video = player.current;
    if (!preview || !video) return;
    previewPlaybackButton.current?.focus();
    let frame: number | undefined;
    function stopAtEnd() {
      if (!video || !preview || video.seeking || video.currentTime < preview.end) return;
      if (endingRef.current) return;
      endingRef.current = true;
      video.pause();
      video.currentTime = Math.max(preview.start, preview.end - 0.001);
      setEnding(true);
      setPlaying(true);
    }
    function monitor() {
      if (frame !== undefined || !video?.requestVideoFrameCallback || video.paused) return;
      frame = video.requestVideoFrameCallback(() => {
        frame = undefined;
        stopAtEnd();
        monitor();
      });
    }
    function stopMonitoring() {
      if (frame !== undefined) video?.cancelVideoFrameCallback?.(frame);
      frame = undefined;
    }
    video.addEventListener('timeupdate', stopAtEnd);
    video.addEventListener('ended', stopAtEnd);
    video.addEventListener('playing', monitor);
    video.addEventListener('pause', stopMonitoring);
    if (!video.paused) monitor();
    return () => {
      stopMonitoring();
      video.removeEventListener('timeupdate', stopAtEnd);
      video.removeEventListener('ended', stopAtEnd);
      video.removeEventListener('playing', monitor);
      video.removeEventListener('pause', stopMonitoring);
    };
  }, [preview]);
  const left = parsePlayerTime(start), right = parsePlayerTime(end);
  const valid = start !== '' && end !== '' && left >= 0 && left < right && right <= material.duration;
  const ready = valid && loaded?.track === track && !trackError;
  async function render() {
    onBusy(true); setBusy(true); setError(''); setResult(''); setProgress(null);
    try { setResult(await service.render(material.id, track, left, right, anchor, resolvedOutro, position, captionScale, setProgress)); }
    catch (e) { setError(String(e)); }
    finally { setBusy(false); setCancelling(false); onBusy(false); }
  }
  async function cancelRender() {
    setCancelling(true);
    try { await service.cancel(material.id); }
    catch (e) { setError(String(e)); setCancelling(false); }
  }
  function playVideo(video: HTMLVideoElement) {
    void video.play().catch(error => {
      if (error instanceof DOMException && error.name === 'AbortError') return;
      setError('Não foi possível iniciar a reprodução.');
    });
  }
  async function openPreview() {
    if (!ready) return;
    setPreparingPreview(true);
    setError('');
    try {
      const [background, outro] = await Promise.all([
        service.frame(material.id, anchor), service.outro(resolvedOutro),
      ]);
      const video = player.current;
      if (!video) return;
      beforePreview.current = { time: video.currentTime, playing: !video.paused };
      setPreview({ start: left / 1000, end: right / 1000, background, outro, selection: resolvedOutro });
      endingRef.current = false; setEnding(false);
      video.currentTime = left / 1000;
      playVideo(video);
    } catch (e) { setError(String(e)); }
    finally { setPreparingPreview(false); }
  }
  function closePreview() {
    const video = player.current, previous = beforePreview.current;
    if (!video || !previous) return;
    endingRef.current = false; setEnding(false);
    setPreview(null);
    beforePreview.current = null;
    if (!previous.playing) video.pause();
    video.currentTime = previous.time;
    if (previous.playing) playVideo(video);
  }
  function togglePreviewPlayback() {
    const video = player.current;
    if (!video || !preview) return;
    if (endingRef.current) {
      if (playing) { setPlaying(false); return; }
      endingRef.current = false; setEnding(false);
      video.currentTime = preview.start;
      playVideo(video);
      return;
    }
    if (!video.paused) {
      video.pause();
      return;
    }
    if (video.currentTime >= preview.end - .002) video.currentTime = preview.start;
    playVideo(video);
  }
  function syncAudio(play = false) {
    const media = player.current, audio = sidecar.current;
    if (!media || !audio) return;
    if (Math.abs(audio.currentTime - media.currentTime) > .15) audio.currentTime = media.currentTime;
    audio.volume = volume; audio.muted = muted; audio.playbackRate = media.playbackRate;
    if (play) void audio.play().catch(() => setError('Não foi possível reproduzir o áudio separado.'));
  }
  function updateClock() {
    const media = player.current;
    if (!media) return;
    setClock({ time: media.currentTime, duration: Number.isFinite(media.duration) ? media.duration : material.duration / 1000,
      aspect: media.videoWidth && media.videoHeight ? media.videoWidth / media.videoHeight : 16 / 9 });
    if (!endingRef.current) setPlaying(!media.paused && !media.ended);
  }
  function togglePlayback() {
    const media = player.current;
    if (!media) return;
    if (preview) togglePreviewPlayback();
    else if (media.paused) playVideo(media);
    else media.pause();
  }
  function seekTo(seconds: number) {
    const media = player.current;
    if (!media) return;
    if (endingRef.current) { endingRef.current = false; setEnding(false); setPlaying(false); }
    const duration = Number.isFinite(media.duration) ? media.duration : clock.duration;
    if (!duration) return;
    media.currentTime = Math.max(preview?.start ?? 0, Math.min((preview?.end ?? duration) - .001, seconds));
    syncAudio();
    updateClock();
  }
  function skipBy(seconds: number) {
    const media = player.current;
    if (!media) return;
    seekTo(media.currentTime + seconds);
    if (seconds > 0) setForwardPulse(current => current + 1);
  }
  async function toggleFullscreen() {
    try {
      if (document.fullscreenElement === mediaShell.current) await document.exitFullscreen();
      else await mediaShell.current?.requestFullscreen();
    } catch { setError('Não foi possível abrir o player em tela cheia.'); }
  }
  const stageStyle: CSSProperties & { '--picture-aspect': number; '--caption-scale': number } = {
    '--picture-aspect': clock.aspect,
    '--caption-scale': captionScale / 100,
    aspectRatio: preview ? undefined : audioOnly ? '16 / 7' : clock.aspect,
  };
  const pictureStyle = preview && material.layout ? {
    width: `${material.layout.video_width / 7.2}%`, height: `${material.layout.video_height / 12.8}%`,
  } : undefined;
  function keyboard(event: KeyboardEvent<HTMLDivElement>) {
    const target = event.target;
    if (target instanceof HTMLElement && target.closest('input, textarea, select, [contenteditable="true"]')) return;
    const media = player.current;
    if (!media || event.altKey || event.ctrlKey || event.metaKey) return;
    if (![' ', 'ArrowLeft', 'ArrowRight', 'ArrowUp', 'ArrowDown'].includes(event.key)) return;
    if (event.key === ' ' && target instanceof HTMLElement && target.closest('button')) return;
    event.preventDefault();
    if (event.key === ' ') {
      if (event.repeat) return;
      togglePlayback();
    } else if (event.key === 'ArrowUp' || event.key === 'ArrowDown') {
      setVolume(current => Math.max(0, Math.min(1, current + (event.key === 'ArrowUp' ? .05 : -.05))));
      setMuted(false);
    } else {
      skipBy(event.key === 'ArrowRight' ? 5 : -5);
    }
  }
  function dragCaption(event: PointerEvent<HTMLDivElement>) {
    if (!event.currentTarget.hasPointerCapture(event.pointerId)) return;
    const plane = event.currentTarget.parentElement?.getBoundingClientRect();
    if (!plane || !plane.width || !plane.height) return;
    const caption = event.currentTarget.getBoundingClientRect();
    const halfWidth = Math.min(45, caption.width / plane.width * 50);
    const height = Math.min(90, caption.height / plane.height * 100);
    setPosition({ x: Math.max(halfWidth, Math.min(100 - halfWidth, (event.clientX - dragOffset.current.x - plane.left) / plane.width * 100)),
      y: Math.max(height, Math.min(98, (event.clientY - dragOffset.current.y - plane.top) / plane.height * 100)) });
  }
  return <>
    <div className="clip-title"><h2>{jumpSpan ? jumpSpan.videoTitle : material.name}</h2>
      {allowClips && material.video && <button type="button" aria-expanded={editing} onClick={() => setEditing(!editing)}>{editing ? 'Recolher edição' : 'Editar corte'}</button>}
    </div>
    {jumpSpan && <p className="clip-jump-banner" role="status">Trecho citado posicionado em <strong>{formatPlayerTime(Math.round(jumpSpan.startSec * 1000))} – {formatPlayerTime(Math.round(jumpSpan.endSec * 1000))}</strong></p>}
    {busy && <div className="clip-render-progress">
      <label>Renderizando o corte <progress max={100} value={progress?.percent} /></label>
      <div>
        <span>{renderStatus(progress)}</span>
        <button type="button" disabled={!progress || cancelling} onClick={() => void cancelRender()}>
          {cancelling ? 'Cancelando…' : 'Cancelar'}
        </button>
      </div>
    </div>}
    <div className={'clip-desk' + (editing && material.video ? ' editing' : '') + (preview ? ' previewing' : '')}><div className="clip-screen">
    <div className="clip-media-shell" ref={mediaShell} tabIndex={0} role="group" aria-label="Player de mídia" onKeyDownCapture={keyboard}
      onPointerDownCapture={event => {
        if (event.target instanceof HTMLElement && !event.target.closest('button, input, select, textarea')) mediaShell.current?.focus({ preventScroll: true });
      }}>
    <div style={stageStyle} className={preview ? 'clip-stage clip-preview-frame' + (ending ? ' ending ' + preview.selection.transition : '') : 'clip-stage clip-player-frame' + (audioOnly ? ' audio-only' : '')}>
    {preview && <img className="clip-preview-background" src={preview.background} alt="" />}
    <video ref={player} onClick={togglePlayback} onDoubleClick={() => void toggleFullscreen()} controls={false} disablePictureInPicture autoPlay playsInline preload="metadata" src={material.video ?? material.audio ?? undefined}
      style={pictureStyle}
      onPlay={() => { if (!endingRef.current) setPlaying(true); }} onEnded={() => { if (!endingRef.current) setPlaying(false); }}
      onPlaying={() => { const media = player.current; if (media) { if (media.muted !== muted) media.muted = muted; media.volume = volume; } syncAudio(true); setPlaying(true); }} onSeeked={() => syncAudio()} onTimeUpdate={() => { syncAudio(); updateClock(); }} onLoadedMetadata={() => { updateClock(); syncMediaToJump(); }} onDurationChange={updateClock}
      onPause={() => { sidecar.current?.pause(); if (!endingRef.current) setPlaying(false); }} onWaiting={() => sidecar.current?.pause()}
      onRateChange={() => syncAudio()}
      onError={() => setError('O player não conseguiu reproduzir este formato. Confira os codecs de mídia instalados.')} />
    <div className="clip-caption-plane" style={pictureStyle}>
      <div className="clip-preview-caption" hidden={!captionsVisible} title="Arraste para posicionar a legenda"
        onPointerDown={event => {
          if (busy || ending) return;
          const box = event.currentTarget.getBoundingClientRect();
          dragOffset.current = { x: event.clientX - box.left - box.width / 2, y: event.clientY - box.bottom };
          event.currentTarget.setPointerCapture(event.pointerId);
          event.preventDefault();
        }}
        onPointerMove={dragCaption} onPointerUp={event => { if (event.currentTarget.hasPointerCapture(event.pointerId)) event.currentTarget.releasePointerCapture(event.pointerId); }}
        style={{ left: `${position.x}%`, top: `${position.y}%`, fontSize: preview && material.layout ? `${material.layout.caption_size * captionScale / 720}cqw` : undefined }}>
        <span ref={previewCaption} />
      </div>
    </div>
    {preview && ending && <OutroPreview image={preview.outro} transition={preview.selection.transition}
      playing={playing} onDone={() => setPlaying(false)} />}
    </div>
    <PlayerControls playing={playing} time={clock.time} duration={clock.duration} minTime={preview?.start ?? 0} maxTime={preview?.end ?? clock.duration} volume={volume} muted={muted}
      audioOnly={audioOnly} canShowVideo={!!material.video && !preview} captions={captionsVisible} tracks={material.tracks}
      track={track} fullscreen={fullscreen} lockTrack={busy || preparingPreview || !!preview}
      captionScale={captionScale} lockCaptionScale={busy || preparingPreview} onCaptionScale={setCaptionScale}
      forwardPulse={forwardPulse} onPlay={togglePlayback} onSeek={seekTo} onSkip={skipBy} onVolume={value => { setVolume(value); setMuted(false); }}
      onMute={() => { if (volume === 0) { setVolume(.5); setMuted(false); } else setMuted(!muted); }}
      onAudioOnly={() => setAudioOnly(!audioOnly)} onCaptions={() => setCaptionsVisible(!captionsVisible)}
      onTrack={value => { setTrack(value); setTrackError(''); }} onFullscreen={() => void toggleFullscreen()} />
    </div>
    {preview && <div className="clip-preview-actions">
      <button ref={previewPlaybackButton} type="button" onClick={togglePreviewPlayback}>{playing ? 'Pausar prévia' : 'Reproduzir prévia'}</button>
      <button type="button" onClick={closePreview}>Voltar à gravação</button>
    </div>}
    {material.video && material.audio && !material.embedded_audio && <audio ref={sidecar} src={material.audio} preload="auto" />}
    {material.tracks.length === 0 && <p>Inclua uma faixa VTT na pasta para acompanhar e exportar legendas.</p>}
    {trackError && <p role="alert">{trackError}</p>}
    </div>
    {allowClips && material.video && <aside className="clip-editor" hidden={!editing} aria-label="Edição do corte"><fieldset disabled={busy || preparingPreview}><legend>Corte vertical</legend>
      <p>MP4 · 720 × 1280 · imagem inteira centralizada</p>
      {([{ label: 'Início', value: start, set: setStart }, { label: 'Fim', value: end, set: setEnd }]).map(field =>
        <div className="clip-mark" key={field.label}><label>{field.label} (min:seg)<input disabled={!!preview} placeholder="00:00.000" type="text" value={field.value} onChange={e => field.set(e.target.value)} /></label>
          <button disabled={!!preview} type="button" onClick={() => field.set(formatPlayerTime((player.current?.currentTime ?? 0) * 1000))}>Marcar {field.label.toLowerCase()} aqui</button></div>)}
      {end && !valid && <p role="status">Use minutos:segundos.milissegundos. O fim deve vir após o início, dentro da duração do vídeo.</p>}
      <section className="clip-composition" aria-label="Composição do corte">
        <label>Texto âncora
          <textarea rows={3} maxLength={MAX_ANCHOR} disabled={!!preview} value={anchor}
            onChange={event => setAnchor(event.target.value)} />
        </label>
        <div className="clip-credits">
          <span>Créditos do vídeo</span>
          {material.credits?.title ? <strong>{material.credits.title}</strong> : <small>Título indisponível no manifesto.</small>}
          {!material.credits?.has_thumbnail && <small>Miniatura indisponível nesta pasta.</small>}
        </div>
      </section>
      <section className="clip-composition" aria-label="Encerramento">
        <h3>Antes do próximo vídeo</h3>
        <label>Transição<select disabled={!!preview} value={transition} onChange={event => setTransition(event.target.value)}>
          <option value="random">Aleatória</option>
          {transitions.map(item => <option key={item.id} value={item.id}>{item.label}</option>)}
        </select></label>
        <label>Frase<select disabled={!!preview} value={phrase} onChange={event => setPhrase(event.target.value)}>
          <option value="random">Aleatória</option>
          {phrases.map((text, index) => <option key={text} value={index}>{text}</option>)}
        </select></label>
        <p>{phrases[resolvedOutro.phrase]}</p>
        <small>Tiago 1:22 · {transitions.find(item => item.id === resolvedOutro.transition)?.label} · 4,8 s</small>
        <button type="button" disabled={!!preview} onClick={() => setSelection(randomOutro())}>Sortear novamente</button>
      </section>
      <div className="clip-editor-actions">
        <button type="button" disabled={!ready || !!preview} onClick={() => void openPreview()}>
          {preparingPreview ? 'Preparando prévia…' : 'Prévia do corte'}
        </button>
        <button className="primary" type="button" disabled={!ready} onClick={() => void render()}>Exportar MP4 com legenda</button>
      </div>
    </fieldset></aside>}
    </div>
    {result && <p role="status">Corte salvo em <strong>{result}</strong> <button type="button" onClick={() => void service.showExports(material.id).catch(e => setError(String(e)))}>Abrir pasta do corte</button></p>}
    {error && <p role="alert">{error}</p>}
  </>;
}

function renderStatus(progress: ClipProgress | null): string {
  if (!progress?.percent) return 'Preparando arquivos…';
  if (progress.remainingSeconds === null) return `${progress.percent}% · Finalizando o MP4…`;
  const minutes = Math.floor(progress.remainingSeconds / 60);
  const seconds = progress.remainingSeconds % 60;
  const remaining = minutes > 0 ? `${minutes} min ${seconds} s` : `${seconds} s`;
  return `${progress.percent}% · Cerca de ${remaining} restantes`;
}

const transitions: { id: ClipOutro['transition']; label: string }[] = [
  { id: 'dissolve', label: 'Dissolução curta' }, { id: 'slide', label: 'Deslize lateral' },
  { id: 'wipe', label: 'Linha de passagem' }, { id: 'recede', label: 'Recolher o quadro' },
];
const phrases = [
  'Não adianta assistir a diversos conteúdos sem pôr em prática o que você aprende.',
  'Vale mais refletir sobre um ensinamento e vivê-lo do que assistir a muitos vídeos e continuar do mesmo jeito.',
  'Antes de buscar mais conteúdo, escolha um ensinamento deste vídeo e coloque-o em prática.',
];
function randomOutro(): ClipOutro {
  return { transition: transitions[Math.floor(Math.random() * transitions.length)]!.id,
    phrase: Math.floor(Math.random() * phrases.length), verse: 0 };
}

function OutroPreview({ image, transition, playing, onDone }: {
  image: string; transition: ClipOutro['transition']; playing: boolean; onDone(): void;
}) {
  const ref = useRef<HTMLDivElement>(null);
  const elapsed = useRef(0);
  useEffect(() => {
    if (!playing) return;
    let previous: number | undefined, frame = 0;
    function tick(now: number) {
      if (previous !== undefined) elapsed.current += now - previous;
      previous = now;
      ref.current?.parentElement?.style.setProperty('--exit', String(Math.min(1, elapsed.current / 360)));
      const index = Math.min(23, Math.floor(elapsed.current * 30 / 1000));
      ref.current?.style.setProperty('--sprite-x', String(index % 6 * 20) + '%');
      ref.current?.style.setProperty('--sprite-y', String(Math.floor(index / 6) * 100 / 3) + '%');
      if (elapsed.current >= 4800) onDone();
      else frame = requestAnimationFrame(tick);
    }
    frame = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(frame);
  }, [playing, onDone]);
  return <div ref={ref} className={'clip-outro ' + transition} style={{ animationPlayState: playing ? 'running' : 'paused' }}>
    <div className="clip-outro-card" role="img" aria-label="Antes do próximo vídeo · reflexão e versículo" style={{ backgroundImage: `url("${image}")` }} />
  </div>;
}
