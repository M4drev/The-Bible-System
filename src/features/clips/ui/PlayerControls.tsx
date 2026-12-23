import { useState } from 'react';
import type { CSSProperties } from 'react';
import { formatPlayerTime } from '../application/playerTime';

interface PlayerControlsProps {
  playing: boolean;
  time: number;
  duration: number;
  minTime: number;
  maxTime: number;
  volume: number;
  muted: boolean;
  audioOnly: boolean;
  canShowVideo: boolean;
  captions: boolean;
  tracks: string[];
  track: number;
  fullscreen: boolean;
  lockTrack: boolean;
  forwardPulse: number;
  captionScale: number;
  lockCaptionScale: boolean;
  onCaptionScale(value: number): void;
  onPlay(): void;
  onSeek(seconds: number): void;
  onSkip(seconds: number): void;
  onVolume(value: number): void;
  onMute(): void;
  onAudioOnly(): void;
  onCaptions(): void;
  onTrack(value: number): void;
  onFullscreen(): void;
}

type IconName = 'play' | 'pause' | 'back' | 'forward' | 'volume' | 'muted' | 'captions' | 'font' | 'audio' | 'video' | 'tracks' | 'fullscreen' | 'restore';
function Icon({ name, pulse = false }: { name: IconName; pulse?: boolean }) {
  const paths: Record<IconName, string> = {
    play: 'M8 5 19 12 8 19Z', pause: 'M8 5v14M16 5v14',
    back: 'M8 7H3V2M3 7a9 9 0 1 1-1 8', forward: 'M16 7h5V2M21 7a9 9 0 1 0 1 8',
    volume: 'M4 9v6h4l5 4V5L8 9ZM17 8q5 4 0 8M16 11q2 1 0 2',
    muted: 'M4 9v6h4l5 4V5L8 9ZM17 9l5 6M22 9l-5 6',
    captions: 'M3 5h18v14H3ZM10 10H7v4h3M18 10h-3v4h3',
    font: 'M3 18 8 5l5 13M5 13h6M16 12q5-2 5 2v4M21 15q-6-2-6 1t6 0',
    audio: 'M4 14v-3a8 8 0 0 1 16 0v3M4 12h3v7H4ZM17 12h3v7h-3Z',
    video: 'M3 6h12v12H3ZM15 10l6-3v10l-6-3',
    tracks: 'M3 6h2M8 6h13M3 12h2M8 12h13M3 18h2M8 18h13',
    fullscreen: 'M3 9V3h6M15 3h6v6M21 15v6h-6M9 21H3v-6',
    restore: 'M9 3v6H3M15 3v6h6M21 15h-6v6M9 21v-6H3',
  };
  return <svg className={pulse ? 'clip-skip-pulse' : undefined} viewBox="0 0 24 24" aria-hidden="true" focusable="false"><path d={paths[name]} />
    {(name === 'back' || name === 'forward') && <text x="12" y="15" textAnchor="middle">5</text>}
  </svg>;
}

function rangeStyle(value: number, min: number, max: number): CSSProperties & { '--range-ratio': number } {
  return { '--range-ratio': max > min ? Math.max(0, Math.min(1, (value - min) / (max - min))) : 0 };
}

export function PlayerControls(props: PlayerControlsProps) {
  const [tracksOpen, setTracksOpen] = useState(false);
  const [fontOpen, setFontOpen] = useState(false);
  function button(label: string, icon: IconName, action: () => void, pressed?: boolean, disabled = false) {
    return <button type="button" title={label} aria-label={label} aria-pressed={pressed} disabled={disabled} onClick={action}>
      <Icon key={icon === 'forward' ? props.forwardPulse : icon} name={icon} pulse={icon === 'forward' && props.forwardPulse > 0} />
    </button>;
  }
  return <div className="clip-player-controls" onKeyDown={event => { if (event.key === 'Escape') { setTracksOpen(false); setFontOpen(false); } }}>
    <input className="clip-range clip-timeline" aria-label="Posição da reprodução" type="range" min={props.minTime} max={props.maxTime || 1}
      style={rangeStyle(props.time, props.minTime, props.maxTime || 1)}
      step="any" value={Math.max(props.minTime, Math.min(props.time, props.maxTime || 1))} onChange={event => props.onSeek(Number(event.target.value))} onKeyDown={event => {
        if (event.key === 'ArrowLeft' || event.key === 'ArrowRight') {
          event.preventDefault();
          props.onSkip(event.key === 'ArrowRight' ? 5 : -5);
        } else if (event.key === ' ') { event.preventDefault(); if (!event.repeat) props.onPlay(); }
      }} />
    <div className="clip-player-buttons">
      {button('Voltar 5 segundos', 'back', () => props.onSkip(-5))}
      {button(props.playing ? 'Pausar' : 'Reproduzir', props.playing ? 'pause' : 'play', props.onPlay)}
      {button('Avançar 5 segundos', 'forward', () => props.onSkip(5))}
      <output className="clip-player-time">{formatPlayerTime(props.time * 1000).split('.')[0]} / {formatPlayerTime(props.duration * 1000).split('.')[0]}</output>
      <div className="clip-volume">
        {button(props.muted || props.volume === 0 ? 'Ativar som' : 'Silenciar', props.muted || props.volume === 0 ? 'muted' : 'volume', props.onMute)}
        <input className="clip-range" aria-label="Volume" type="range" min={0} max={1} step={.05} value={props.muted ? 0 : props.volume}
          style={rangeStyle(props.muted ? 0 : props.volume, 0, 1)}
          onChange={event => props.onVolume(Number(event.target.value))} />
      </div>
      {button('Mostrar legenda no player', 'captions', props.onCaptions, props.captions, props.tracks.length === 0)}
      <div className="clip-caption-picker">
        <button type="button" title="Tamanho da legenda" aria-label="Tamanho da legenda" aria-expanded={fontOpen}
          disabled={props.tracks.length === 0} onClick={() => { setFontOpen(!fontOpen); setTracksOpen(false); }}><Icon name="font" /></button>
        {fontOpen && <div className="clip-track-menu clip-caption-settings" role="group" aria-label="Tamanho da legenda">
          <span>Tamanho da legenda</span>
          <div>
            <button type="button" aria-label="Diminuir fonte da legenda" disabled={props.lockCaptionScale || props.captionScale <= 50}
              onClick={() => props.onCaptionScale(Math.max(50, props.captionScale - 10))}>A−</button>
            <output aria-live="polite">{props.captionScale}%</output>
            <button type="button" aria-label="Aumentar fonte da legenda" disabled={props.lockCaptionScale || props.captionScale >= 200}
              onClick={() => props.onCaptionScale(Math.min(200, props.captionScale + 10))}>A+</button>
          </div>
          <button type="button" disabled={props.lockCaptionScale || props.captionScale === 100} onClick={() => props.onCaptionScale(100)}>Restaurar 100%</button>
        </div>}
      </div>
      {props.canShowVideo && button(props.audioOnly ? 'Mostrar vídeo' : 'Só áudio com legenda', props.audioOnly ? 'video' : 'audio', props.onAudioOnly, props.audioOnly)}
      {props.tracks.length > 1 && <div className="clip-track-picker">
        <button type="button" aria-label="Faixas de legenda" title="Faixas de legenda" aria-expanded={tracksOpen}
          disabled={props.lockTrack} onClick={() => { setTracksOpen(!tracksOpen); setFontOpen(false); }}><Icon name="tracks" /></button>
        {tracksOpen && <div className="clip-track-menu" role="group" aria-label="Faixas de legenda">
          {props.tracks.map((name, index) => <button key={name} type="button" aria-pressed={props.track === index}
            onClick={() => { props.onTrack(index); setTracksOpen(false); }}>{name}</button>)}
        </div>}
      </div>}
      {button(props.fullscreen ? 'Sair da tela cheia' : 'Tela cheia', props.fullscreen ? 'restore' : 'fullscreen', props.onFullscreen)}
    </div>
  </div>;
}
