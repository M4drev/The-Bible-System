import { useCallback, useEffect, useRef, useState } from 'react';
import type { SyntheticEvent } from 'react';
import type { MaterialRepository } from '../application/ports/MaterialRepository';
import type { Timeline } from '../domain/material';

function message(error: unknown): string { return typeof error === 'string' ? error : error instanceof Error ? error.message : 'Não foi possível abrir a mídia local.'; }
interface Session { url: string; kind: 'audio' | 'video' }

export function useContextPlayer(repository: MaterialRepository, revision: string, initialTime: number, active: boolean, onPlayback: (playing: boolean) => void, defaultKind: 'audio' | 'video' = 'audio') {
  const [session, setSession] = useState<Session | null>(null);
  const [timeline, setTimeline] = useState<Timeline | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [time, setTime] = useState(initialTime);
  const [playing, setPlaying] = useState(false);
  const [captions, setCaptions] = useState(true);
  const [follow, setFollow] = useState(true);
  const element = useRef<HTMLMediaElement | null>(null);
  const current = useRef<Session | null>(null), alive = useRef(true), operation = useRef(0), latestTimeline = useRef(0), lastSecond = useRef(-1);
  const pendingTime = useRef(initialTime), resume = useRef(false);
  const lastTime = useRef(initialTime), loading = useRef(false);
  const visible = useRef(active);

  const updateTime = useCallback(async (ms: number, force = false) => {
    if (!Number.isFinite(ms)) return;
    lastTime.current = ms;
    const second = Math.floor(ms / 1000);
    if (!force && lastSecond.current === second) return;
    lastSecond.current = second;
    const token = ++latestTimeline.current;
    try {
      const next = await repository.timeline(revision, Math.floor(Math.max(0, ms)));
      if (alive.current && token === latestTimeline.current) { setTime(ms); setTimeline(next); }
    } catch (failure) { if (alive.current && token === latestTimeline.current) setError(message(failure)); }
  }, [repository, revision]);
  const seek = useCallback((ms: number) => {
    lastTime.current = ms; pendingTime.current = ms;
    const media = element.current;
    if (media && media.readyState >= 1 && Number.isFinite(media.duration)) { media.currentTime = ms / 1000; pendingTime.current = -1; }
    void updateTime(ms, true);
  }, [updateTime]);

  const open = useCallback(async (kind: 'audio' | 'video', at?: number) => {
    if (current.current?.kind === kind && at === undefined) return;
    const token = ++operation.current;
    const previous = current.current;
    const media = element.current;
    const wanted = at ?? (media ? media.currentTime * 1000 : lastTime.current);
    resume.current = Boolean(media && !media.paused);
    media?.pause(); pendingTime.current = wanted; lastTime.current = wanted; loading.current = true;
    setBusy(true); setError('');
    // Libera o transporte anterior antes de abrir o novo; arquivos permanecem intactos.
    if (previous) { current.current = null; await repository.closeMedia(previous.url).catch(() => {}); }
    try {
      const url = await repository.media(revision, kind);
      if (!alive.current || token !== operation.current || !visible.current && !resume.current) { await repository.closeMedia(url); return; }
      const next = { url, kind }; current.current = next; setSession(next);
      void updateTime(wanted, true);
    } catch (failure) { if (alive.current && token === operation.current) { setError(message(failure)); setSession(null); } }
    finally { if (token === operation.current) { loading.current = false; if (alive.current) setBusy(false); } }
  }, [repository, revision, updateTime]);

  useEffect(() => {
    alive.current = true;
    return () => { alive.current = false; loading.current = false; const s = current.current; current.current = null; if (s) void repository.closeMedia(s.url).catch(() => {}); };
  }, [repository, revision]);
  // Só prepara mídia de uma aba visível; uma aba tocando pode continuar em segundo plano.
  useEffect(() => {
    visible.current = active;
    if (active && !current.current && !loading.current) void open(defaultKind, lastTime.current);
    if (!active && !playing && current.current) {
      const old = current.current; current.current = null;
      const token = ++operation.current;
      void repository.closeMedia(old.url).then(() => { if (alive.current && token === operation.current) setSession(null); }).catch(() => {});
    }
  }, [active, playing, open, repository, defaultKind]);
  useEffect(() => { onPlayback(playing); }, [onPlayback, playing]);

  const properties = {
    ref(node: HTMLMediaElement | null) { element.current = node; }, controls: true, preload: 'metadata' as const, src: session?.url,
    onCanPlay() {
      if (pendingTime.current >= 0) { const wanted = pendingTime.current; pendingTime.current = -1; seek(wanted); }
      if (resume.current && element.current) { resume.current = false; void element.current.play().catch(() => {}); }
    },
    onPlay(e: SyntheticEvent<HTMLMediaElement>) { if (e.currentTarget === element.current) setPlaying(true); }, onPause(e: SyntheticEvent<HTMLMediaElement>) { if (e.currentTarget === element.current) setPlaying(false); }, onEnded(e: SyntheticEvent<HTMLMediaElement>) { if (e.currentTarget === element.current) setPlaying(false); },
    onTimeUpdate(e: SyntheticEvent<HTMLMediaElement>) { void updateTime(e.currentTarget.currentTime * 1000); },
    onSeeked(e: SyntheticEvent<HTMLMediaElement>) { void updateTime(e.currentTarget.currentTime * 1000, true); },
    onError() { setError('Não foi possível reproduzir este arquivo. Confira os codecs locais ou tente a outra mídia disponível.'); },
  };
  return { session, timeline, busy, error, time, playing, captions, setCaptions, follow, setFollow, seek, open, properties };
}
