import { useEffect, useId, useRef, useState } from 'react';
import type { PointerEvent } from 'react';
import type { MaterialRepository } from '../application/ports/MaterialRepository';
import type { Catalog, ContextPage, Feedback, Occurrence, Target } from '../domain/material';
import type { ContextSelection } from '@/features/workspace/domain/workspace';
import { matchesAddress, targetLabel, timeLabel } from '../domain/material';
import { useContextPlayer } from './useContextPlayer';

type InfoTab = 'overview' | 'references' | 'transcript' | 'marks' | 'source';
const infoTabs: { id: InfoTab; title: string }[] = [
  { id: 'overview', title: 'Visão geral' }, { id: 'references', title: 'Passagens' },
  { id: 'transcript', title: 'Transcrição' }, { id: 'marks', title: 'Marcações' },
  { id: 'source', title: 'Fonte' },
];
function message(failure: unknown): string { return typeof failure === 'string' ? failure : failure instanceof Error ? failure.message : 'Não foi possível consultar o contexto.'; }

export function MaterialContextPanel({ repository, selection, active, onBible, onPlayback }: {
  repository: MaterialRepository; selection: ContextSelection; active: boolean;
  onBible(target: Target): void; onPlayback(playing: boolean): void;
}) {
  const [catalog, setCatalog] = useState<Catalog | null>(null);
  const [content, setContent] = useState<ContextPage | null>(null);
  const [page, setPage] = useState(0), [info, setInfo] = useState<InfoTab>('overview');
  const [error, setError] = useState(''), [feedbackBusy, setFeedbackBusy] = useState(false);
  const [markFilter, setMarkFilter] = useState('');
  const [ratio, setRatio] = useState(.5), [stacked, setStacked] = useState(false);
  const body = useRef<HTMLDivElement>(null), transcript = useRef<HTMLDivElement>(null);
  const pendingCue = useRef<number | null>(null);
  const uid = useId();
  const material = catalog?.materials.find(m => m.revision === selection.revision);
  const available = material?.media ?? [];
  const player = useContextPlayer(repository, selection.revision, selection.startMs,
    Boolean(active && available.length), onPlayback, available.some(m => m.kind === 'audio') ? 'audio' : 'video');
  const { seek } = player;

  useEffect(() => {
    let alive = true;
    void repository.open().then(value => { if (alive) setCatalog(value); }, (failure: unknown) => { if (alive) setError(message(failure)); });
    return () => { alive = false; };
  }, [repository]);
  useEffect(() => {
    let alive = true;
    void repository.context(selection.revision, selection.contextId, page).then(value => {
      if (!alive) return; setContent(value);
      const wanted = pendingCue.current;
      if (wanted !== null) { const cue = value.cues.find(c => c.ordinal === wanted); if (cue) { pendingCue.current = null; seek(cue.start_ms); } }
    }, (failure: unknown) => { if (alive) setError(message(failure)); });
    return () => { alive = false; };
  }, [repository, selection.revision, selection.contextId, page, seek]);
  useEffect(() => { seek(selection.startMs); }, [selection, seek]);
  useEffect(() => {
    const element = body.current; if (!element) return;
    const observer = new ResizeObserver(entries => { const entry = entries[0]; if (entry) setStacked(entry.contentRect.width < 580); });
    observer.observe(element); return () => observer.disconnect();
  }, []);
  useEffect(() => {
    if (info === 'transcript' && player.follow) transcript.current?.querySelector('[data-current="true"]')?.scrollIntoView({ block: 'nearest' });
  }, [info, player.follow, player.timeline]);

  function goToCue(ordinal: number) {
    if (!content) return;
    const cue = content.cues.find(c => c.ordinal === ordinal);
    if (cue) player.seek(cue.start_ms);
    else { pendingCue.current = ordinal; setPage(Math.floor((ordinal - content.context.selector[0]) / 80)); }
    setInfo('transcript');
  }
  async function feedback(target: string, value: Feedback) {
    setFeedbackBusy(true); setError('');
    try { await repository.feedback(selection.revision, target, value); setContent(await repository.context(selection.revision, selection.contextId, page)); }
    catch (failure) { setError(message(failure)); }
    finally { setFeedbackBusy(false); }
  }
  function references(occurrences: Occurrence[], compact = false) {
    return occurrences.map(occurrence => {
      const mark = content?.marks.find(m => m.id === occurrence.mark_id);
      const time = 'start_ms' in occurrence && typeof occurrence.start_ms === 'number' ? occurrence.start_ms : mark?.start_ms;
      return <li key={occurrence.id} className="context-reference">
        <div className="reference-heading"><span className="eyebrow">{occurrence.role === 'main' ? 'Principal' : occurrence.role === 'support' ? 'Apoio' : 'Menção breve'}</span>{time !== undefined && <button type="button" className="text-button" onClick={() => player.seek(time)}>{timeLabel(time)} ↗</button>}</div>
        {occurrence.target_mode !== 'single' && <p className="material-meta">{occurrence.target_mode === 'alternatives' ? 'Possibilidades alternativas' : 'Passagens combinadas'}</p>}
        {occurrence.targets.map(target => {
          const value = content?.feedback.find(f => f.id === target.id)?.value;
          return <div key={target.id} className="material-target"><div className="target-line"><button type="button" className="reference-link" onClick={() => onBible(target)}>{targetLabel(target).replace(target.book_id, catalog?.books.find(b => b.id === target.book_id)?.name ?? target.book_id)} ↗</button><span className="reference-badge">{target.certainty === 'candidate' ? 'Candidata' : target.address_origin === 'inferred' ? 'Inferida' : 'Pronunciada'}</span></div>
            {!compact && <details className="personal-review"><summary>{value === 'approved' ? '✓ Aprovado por você' : value === 'incorrect' ? 'Você indicou que não corresponde' : 'Conferir referência'}</summary>
              <p className="material-meta">Avaliação pessoal deste alvo. Não altera a fonte ou a revisão global.</p><div className="material-actions"><button type="button" disabled={feedbackBusy} onClick={() => void feedback(target.id, 'approved')}>Aprovar correspondência</button><button type="button" disabled={feedbackBusy} onClick={() => void feedback(target.id, 'incorrect')}>Não corresponde</button><button type="button" disabled={feedbackBusy} onClick={() => void feedback(target.id, null)}>Desfazer avaliação</button></div>
            </details>}
          </div>;
        })}
        {!compact && <><p>{occurrence.rationale}</p>{occurrence.spoken_reference && <p className="material-meta">Endereço pronunciado: {occurrence.spoken_reference}</p>}</>}
      </li>;
    });
  }
  function beginResize(event: PointerEvent<HTMLDivElement>) {
    if (event.button !== 0) return; event.currentTarget.focus(); event.preventDefault(); const element = event.currentTarget;
    element.setPointerCapture(event.pointerId);
    const move = (e: globalThis.PointerEvent) => {
      const box = body.current?.getBoundingClientRect(); if (!box) return;
      setRatio(Math.max(.28, Math.min(.72, stacked ? (e.clientY - box.top) / box.height : (e.clientX - box.left) / box.width)));
    };
    const done = () => { element.removeEventListener('pointermove', move); element.removeEventListener('pointerup', done); element.removeEventListener('pointercancel', done); };
    element.addEventListener('pointermove', move); element.addEventListener('pointerup', done); element.addEventListener('pointercancel', done);
  }
  const track = material?.source.generation === 'published' ? 'Publicada' : material?.source.generation === 'automatic_translation' ? 'Tradução automática' : material?.source.generation === 'automatic_transcription' ? 'Transcrição automática' : 'Origem desconhecida';
  const outside = content && player.timeline?.cues.some(c => c.ordinal < content.context.selector[0] || c.ordinal > content.context.selector[1]);
  return <article className="material-context" aria-label={'Contexto: ' + (content?.context.title ?? 'carregando')}>
    <header className="context-heading"><div><p className="eyebrow">Contexto de aprendizagem</p><h1>{content?.context.title ?? 'Abrindo contexto…'}</h1><p className="material-meta">{material?.title}</p></div></header>
    {(error || player.error) && <p role="alert" className="reader-error">{error || player.error}</p>}
    <div ref={body} className={'context-main' + (stacked ? ' context-stacked' : '')} style={stacked ? { gridTemplateRows: `minmax(200px, ${ratio}fr) 8px minmax(0, ${1 - ratio}fr)` } : { gridTemplateColumns: `minmax(0, ${ratio}fr) 8px minmax(0, ${1 - ratio}fr)` }}>
      <section className="context-media" aria-label="Reprodução do material">
        <div className="media-toolbar"><span className="eyebrow">{player.session?.kind === 'video' ? 'Vídeo local' : 'Áudio local'}</span><div>
          {available.some(m => m.kind === 'audio') && <button type="button" aria-pressed={player.session?.kind === 'audio'} disabled={player.busy} onClick={() => void player.open('audio')}>Áudio</button>}
          {available.some(m => m.kind === 'video') && <button type="button" aria-pressed={player.session?.kind === 'video'} disabled={player.busy} onClick={() => void player.open('video')}>Vídeo</button>}
          <button type="button" aria-label="Mostrar fala na mídia" aria-pressed={player.captions} onClick={() => player.setCaptions(!player.captions)}>CC</button>
        </div></div>
        <div className={'media-stage ' + (player.session?.kind === 'video' ? 'video-stage' : 'audio-stage')}>
          {(!player.session || player.session.kind === 'audio') && <div className="audio-cover"><span className="audio-glyph" aria-hidden="true">◉</span><span className="eyebrow">Ouvir e compreender</span><h2>{content?.context.title ?? 'Preparando o material'}</h2><span className="audio-position">{timeLabel(player.time)}</span></div>}
          {player.session && (player.session.kind === 'audio' ? <audio key={player.session.url} className="material-audio" {...player.properties} /> : <video key={player.session.url} className="material-video" playsInline {...player.properties} />)}
          {player.busy && <p role="status" className="media-loading">Preparando mídia local…</p>}
          {!available.length && material && <p className="media-loading">Este material possui somente transcrição local.</p>}
          {player.captions && <div className="media-captions" aria-label="Fala atual na mídia">{player.timeline?.cues.map(c => <span key={c.ordinal}>{c.text} </span>)}{!player.timeline?.cues.length && <span>{player.busy ? 'Carregando a fala…' : 'A fala acompanha a posição da mídia.'}</span>}</div>}
        </div>
        <div className="media-bottom"><span>{track} · {material?.source.language ?? '—'}</span><button type="button" className="text-button" onClick={() => setInfo('transcript')}>Ler transcrição →</button></div>
        {outside && <p className="outside-context">Você está fora deste contexto. <button type="button" onClick={() => player.seek(selection.startMs)}>Voltar ao trecho</button></p>}
      </section>
      <div role="separator" tabIndex={0} aria-label="Redimensionar mídia e informações" aria-orientation={stacked ? 'horizontal' : 'vertical'} aria-valuemin={28} aria-valuemax={72} aria-valuenow={Math.round(ratio * 100)} className="context-divider" onPointerDown={beginResize} onKeyDown={e => {
        if (['ArrowLeft', 'ArrowRight', 'ArrowUp', 'ArrowDown', 'Home', 'End', 'Enter'].includes(e.key)) { e.preventDefault(); setRatio(r => e.key === 'Home' ? .28 : e.key === 'End' ? .72 : e.key === 'Enter' ? .5 : Math.max(.28, Math.min(.72, r + (e.key === 'ArrowLeft' || e.key === 'ArrowUp' ? -.05 : .05)))); }
      }} />
      <section className="context-information" aria-label="Informações do contexto">
        <nav role="tablist" aria-label="Consultar contexto" className="context-tabs">{infoTabs.map((tab, index) => <button type="button" key={tab.id} role="tab" id={uid + tab.id} aria-controls={uid + 'info'} aria-selected={info === tab.id} tabIndex={info === tab.id ? 0 : -1} onClick={() => setInfo(tab.id)} onKeyDown={e => {
          if (!['ArrowLeft', 'ArrowRight'].includes(e.key)) return; e.preventDefault(); const next = infoTabs[(index + (e.key === 'ArrowLeft' ? -1 : 1) + infoTabs.length) % infoTabs.length]; if (next) { setInfo(next.id); document.getElementById(uid + next.id)?.focus(); }
        }}>{tab.title}</button>)}</nav>
        <div role="tabpanel" id={uid + 'info'} aria-labelledby={uid + info} className="context-info-scroll" ref={transcript}>
          {!content && <p role="status">Carregando informações…</p>}
          {content && info === 'overview' && <><h2>Sobre este contexto</h2><p>{content.context.summary}</p><div className="context-statistics"><span>{content.occurrences.length} ocorrências</span><span>{content.marks.filter(m => m.kind === 'testimony').length} relatos</span></div>
            {selection.passage.book && <><h3>Passagem consultada</h3><ul className="reference-list">{references(content.occurrences.filter(o => o.targets.some(t => matchesAddress(t, selection.passage))), true)}</ul></>}
            <h3>Na posição atual</h3><ul className="reference-list">{references(player.timeline?.current ?? [], true)}</ul>{!player.timeline?.current.length && <p className="material-meta">Nenhuma citação registrada neste instante.</p>}
            <h3>Próximas citações</h3><ul className="reference-list">{references(player.timeline?.next ?? [], true)}</ul><button type="button" onClick={() => setInfo('references')}>Consultar todas as passagens →</button></>}
          {content && info === 'references' && <><h2>Passagens deste contexto</h2><p className="material-meta">Principais, apoios e candidatas. A equivalência com a BLIVRE permanece não verificada; cada ocorrência conserva sua posição e evidência.</p><ul className="reference-list">{references(content.occurrences)}</ul></>}
          {content && info === 'transcript' && <><header className="transcript-heading"><h2>Transcrição completa</h2><label className="inline-check"><input type="checkbox" checked={player.follow} onChange={e => player.setFollow(e.target.checked)} />Acompanhar fala</label></header><p className="material-meta">O contexto é contínuo. As páginas limitam apenas o texto carregado.</p>
            {content.cues.map(c => <p key={c.ordinal} data-current={player.timeline?.cues.some(n => n.ordinal === c.ordinal) ?? false} className="material-cue"><button type="button" className="text-button" onClick={() => player.seek(c.start_ms)}>{timeLabel(c.start_ms)}</button><span>{c.text}</span></p>)}
            <nav className="result-pagination" aria-label="Páginas do contexto"><button type="button" disabled={page === 0} onClick={() => setPage(page - 1)}>← Texto anterior</button><span>{page + 1}</span><button type="button" disabled={!content.has_more} onClick={() => setPage(page + 1)}>Continuar →</button></nav></>}
          {content && info === 'marks' && <><h2>Navegar pelo contexto</h2><label>Tipo de marcação<select value={markFilter} onChange={e => setMarkFilter(e.target.value)}><option value="">Todas</option><option value="citation">Citações</option><option value="testimony">Relatos e testemunhos</option><option value="application">Aplicações</option><option value="resumption">Retomadas</option></select></label><ul className="mark-list">{content.marks.filter(m => !markFilter || m.kind === markFilter).map(m => <li key={m.id}><button type="button" onClick={() => { player.seek(m.start_ms); goToCue(m.selector[0]); }}><time>{timeLabel(m.start_ms)}</time><span>{m.title}<small>{m.kind === 'testimony' ? 'Relato/testemunho' : m.kind === 'resumption' ? 'Retomada' : m.kind === 'application' ? 'Aplicação' : 'Citação'}</small></span></button></li>)}</ul>{content.context.resumes_context_id && <p>Retoma o contexto {content.context.resumes_context_id}.</p>}</>}
          {content && info === 'source' && <><h2>Fonte e proveniência</h2><p>{material?.title}</p><p className="source-url">{material?.url}</p><p>Faixa: {track} · {material?.source.language}</p><label>Faixa textual<select value={material?.source.track_id ?? ''} onChange={() => {}}><optgroup label={track === 'Publicada' ? 'Publicadas' : track === 'Origem desconhecida' ? track : 'Automáticas'}><option value={material?.source.track_id ?? ''}>{material?.source.language} · {track}</option></optgroup></select></label><p className="material-meta">Somente a faixa preparada está instalada. Associação do professor ao material não atribui falas individuais.</p>
            <dl><dt>Versão do material</dt><dd>{material?.source.material_version_id}</dd><dt>Revisão local</dt><dd>{selection.revision}</dd></dl><p>Permissão de distribuição não verificada; uso local. As observações abaixo preservam as incertezas da preparação.</p>{material?.notes.map(note => <p key={note}>{note}</p>)}</>}
        </div>
      </section>
    </div>
  </article>;
}
