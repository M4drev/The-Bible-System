import { useEffect, useRef, useState } from 'react';
import type { CSSProperties, PointerEvent, ReactNode } from 'react';
import { activate, addTab, closeTab, geometry, moveTab, panes, resize, splitTab } from '../domain/workspace';
import type { Dock, Pane, Rect, StudyTab, Workspace } from '../domain/workspace';
import './StudyWorkspace.css';

const DRAG_TYPE = 'application/x-tbs-study-tab';
function position(rect: Rect): CSSProperties { return { left: rect.x + '%', top: rect.y + '%', width: rect.width + '%', height: rect.height + '%' }; }
function id(): string { return crypto.randomUUID(); }

export function StudyWorkspace({ state, update, renderTab, playing, storageError }: {
  state: Workspace; update(change: (state: Workspace) => Workspace): void;
  renderTab(tab: StudyTab, visible: boolean): ReactNode; playing: string | null; storageError: boolean;
}) {
  const area = useRef<HTMLDivElement>(null);
  const [narrow, setNarrow] = useState(() => matchMedia('(max-width: 52rem)').matches);
  const [expanded, setExpanded] = useState<string | null>(null);
  const [menu, setMenu] = useState<string | null>(null);
  const [dragged, setDragged] = useState<string | null>(null);
  const [drop, setDrop] = useState<{ pane: string; dock: Dock } | null>(null);
  const [resizing, setResizing] = useState(false);
  const layout = geometry(state.root);
  const single = expanded || narrow ? state.focused : null;
  const activeTabs = layout.panes.map(p => p.pane.active).join('|');
  useEffect(() => {
    const reveal = () => { for (const id of activeTabs.split('|')) {
      const tab = document.getElementById('tab-' + id)?.closest<HTMLElement>('.pane-tab');
      const strip = tab?.parentElement;
      if (!tab || !strip || !tab.offsetParent) continue;
      const box = tab.getBoundingClientRect(), viewport = strip.getBoundingClientRect();
      if (box.right > viewport.right) strip.scrollLeft += box.right - viewport.right;
      else if (box.left < viewport.left) strip.scrollLeft -= viewport.left - box.left;
    } };
    reveal();
    const observer = new ResizeObserver(reveal);
    document.querySelectorAll('.pane-tabs').forEach(strip => observer.observe(strip));
    return () => observer.disconnect();
  }, [activeTabs, single]);
  useEffect(() => {
    const query = matchMedia('(max-width: 52rem)');
    const changed = () => setNarrow(query.matches);
    query.addEventListener('change', changed);
    return () => query.removeEventListener('change', changed);
  }, []);
  useEffect(() => {
    function key(event: KeyboardEvent) {
      if (event.key === 'F6') {
        event.preventDefault(); const all = panes(state.root);
        const next = all[(all.findIndex(p => p.id === state.focused) + 1) % all.length];
        if (next) { update(s => ({ ...s, focused: next.id })); document.getElementById('pane-' + next.id)?.focus(); }
      }
      if (event.key === 'Escape') { setMenu(null); setDrop(null); setDragged(null); }
    }
    window.addEventListener('keydown', key);
    return () => window.removeEventListener('keydown', key);
  }, [state.root, state.focused, update]);

  function add(kind: 'bible' | 'materials' | 'extraction' | 'sermon-search', target = state.focused) {
    const existing = (kind === 'extraction' || kind === 'sermon-search') && state.tabs.find(t => t.kind === kind);
    if (existing) {
      const owner = panes(state.root).find(p => p.tabs.includes(existing.id));
      if (owner) update(s => activate(s, owner.id, existing.id));
      setMenu(null); return;
    }
    const title = kind === 'bible' ? 'Bíblia' : kind === 'extraction' ? 'Baixar mídia' : kind === 'sermon-search' ? 'Buscar pregações' : 'Materiais';
    const tab: StudyTab = { id: id(), kind, title };
    update(s => addTab(s, tab, target)); setMenu(null);
  }
  function divide(pane: Pane, dock: 'right' | 'bottom') {
    const current = state.tabs.find(t => t.id === pane.active);
    const tab: StudyTab = current && current.kind !== 'extraction' && current.kind !== 'sermon-search' ? { ...current, id: id() } : { id: id(), kind: 'bible', title: 'Bíblia' };
    const paneId = id(), splitId = id();
    update(s => splitTab(s, tab, pane.id, dock, paneId, splitId)); setMenu(null); setExpanded(null);
  }
  function beginResize(event: PointerEvent<HTMLDivElement>, splitId: string, rect: Rect, axis: 'columns' | 'rows') {
    if (event.button !== 0) return;
    event.currentTarget.focus(); event.preventDefault(); event.currentTarget.setPointerCapture(event.pointerId); setResizing(true);
    const element = event.currentTarget;
    function moved(e: globalThis.PointerEvent) {
      const box = area.current?.getBoundingClientRect(); if (!box) return;
      const point = axis === 'columns' ? (e.clientX - box.left) / box.width * 100 : (e.clientY - box.top) / box.height * 100;
      const ratio = (point - (axis === 'columns' ? rect.x : rect.y)) / (axis === 'columns' ? rect.width : rect.height);
      update(s => resize(s, splitId, ratio));
    }
    function done() {
      setResizing(false); element.removeEventListener('pointermove', moved);
      element.removeEventListener('pointerup', done); element.removeEventListener('pointercancel', done);
    }
    element.addEventListener('pointermove', moved); element.addEventListener('pointerup', done); element.addEventListener('pointercancel', done);
  }
  function acceptDrop(tab: string, pane: string, dock: Dock, index?: number) {
    const paneId = id(), splitId = id();
    update(s => moveTab(s, tab, pane, dock, paneId, splitId, index)); setDragged(null); setDrop(null); setExpanded(null);
  }
  const focused = layout.panes.find(p => p.pane.id === state.focused)?.pane;
  const playingTab = state.tabs.find(t => t.id === playing);
  return <div className={'study-workspace' + (resizing ? ' is-resizing' : '') + (dragged ? ' is-dragging' : '')} data-theme={state.theme}>
    <a className="skip-link" href="#study-area">Ir para a área de estudo</a>
    <header className="workspace-toolbar">
      <div className="workspace-brand"><span aria-hidden="true" className="brand-mark">✦</span><span>The Bible System<small>Área de estudo</small></span></div>
      <nav aria-label="Adicionar à área de estudo" className="workspace-actions">
        <button type="button" onClick={() => add('bible')}>＋ Bíblia</button>
        <button type="button" onClick={() => add('materials')}>＋ Materiais</button>
        <button type="button" onClick={() => add('sermon-search')}>Buscar pregações</button>
        <button type="button" onClick={() => add('extraction')}>Baixar mídia</button>
        <button type="button" title="Dividir o painel ativo à direita" disabled={!focused || layout.panes.length >= 8} onClick={() => focused && divide(focused, 'right')}>Dividir painel</button>
      </nav>
      <div className="workspace-utilities">
        <label className="pane-switcher"><span className="visually-hidden">Painel em foco</span><select value={state.focused} onChange={e => { const value = e.target.value; update(s => ({ ...s, focused: value })); setExpanded(null); }}>
          {layout.panes.map(({ pane }, i) => <option key={pane.id} value={pane.id}>{i + 1} · {state.tabs.find(t => t.id === pane.active)?.title ?? 'Painel vazio'}</option>)}
        </select></label>
        <button type="button" aria-label={state.theme === 'dark' ? 'Usar tema claro' : 'Usar tema escuro'} onClick={() => update(s => ({ ...s, theme: s.theme === 'dark' ? 'light' : 'dark' }))}>{state.theme === 'dark' ? '☼' : '☾'}</button>
      </div>
    </header>
    <main id="study-area" ref={area} className="workspace-area" tabIndex={-1} aria-label="Área de estudo com painéis">
      {layout.panes.map(({ pane, rect }, i) => {
        const box = single ? { x: 0, y: 0, width: 100, height: 100 } : rect;
        return <section key={pane.id} id={'pane-' + pane.id} tabIndex={-1} className={'workspace-pane' + (state.focused === pane.id ? ' is-focused' : '')}
          hidden={Boolean(single && single !== pane.id)} style={position(box)} aria-label={'Painel ' + (i + 1)}
          onPointerDown={() => { if (state.focused !== pane.id) update(s => ({ ...s, focused: pane.id })); }}
          onDragOver={event => {
            if (!dragged) return; event.preventDefault(); const bounds = event.currentTarget.getBoundingClientRect();
            const x = (event.clientX - bounds.left) / bounds.width, y = (event.clientY - bounds.top) / bounds.height;
            const dock: Dock = y < .17 ? 'top' : y > .8 ? 'bottom' : x < .2 ? 'left' : x > .8 ? 'right' : 'tab';
            if (drop?.pane !== pane.id || drop.dock !== dock) setDrop({ pane: pane.id, dock });
          }} onDrop={event => { event.preventDefault(); const tab = event.dataTransfer.getData(DRAG_TYPE); if (tab) acceptDrop(tab, pane.id, drop?.pane === pane.id ? drop.dock : 'tab'); }}>
          <header className="pane-tabstrip">
            <div className="pane-tabs" role="tablist" aria-label={'Abas do painel ' + (i + 1)}>
              {pane.tabs.map(tabId => {
                const tab = state.tabs.find(t => t.id === tabId); if (!tab) return null;
                return <div key={tabId} role="presentation" className={'pane-tab' + (pane.active === tabId ? ' is-active' : '')} draggable
                  onDragStart={e => { e.dataTransfer.setData(DRAG_TYPE, tabId); e.dataTransfer.effectAllowed = 'move'; setDragged(tabId); }} onDragEnd={() => { setDragged(null); setDrop(null); }}
                  onDragOver={e => { if (dragged) { e.preventDefault(); e.stopPropagation(); setDrop({ pane: pane.id, dock: 'tab' }); } }}
                  onDrop={e => { e.preventDefault(); e.stopPropagation(); const from = e.dataTransfer.getData(DRAG_TYPE); const index = pane.tabs.filter(t => t !== from).indexOf(tabId); if (from) acceptDrop(from, pane.id, 'tab', Math.max(0, index)); }}>
                  <button type="button" id={'tab-' + tabId} role="tab" aria-selected={pane.active === tabId} aria-controls={'view-' + tabId} tabIndex={pane.active === tabId ? 0 : -1}
                    title={tab.title} onClick={() => update(s => activate(s, pane.id, tabId))}
                    onKeyDown={e => {
                      if (!['ArrowLeft', 'ArrowRight', 'Home', 'End'].includes(e.key)) return; e.preventDefault();
                      const index = pane.tabs.indexOf(tabId);
                      const target = pane.tabs[e.key === 'Home' ? 0 : e.key === 'End' ? pane.tabs.length - 1 : (index + (e.key === 'ArrowLeft' ? -1 : 1) + pane.tabs.length) % pane.tabs.length];
                      if (target) { update(s => activate(s, pane.id, target)); document.getElementById('tab-' + target)?.focus(); }
                    }}><span className="tab-kind" aria-hidden="true">{tab.kind === 'bible' ? '▤' : tab.kind === 'sermon-search' ? '◈' : tab.kind === 'materials' ? '⌕' : '▷'}</span><span>{tab.title}</span>{playing === tabId && <span aria-label="Reproduzindo">●</span>}</button>
                  <button type="button" className="tab-close" aria-label={'Fechar aba ' + tab.title} onClick={() => update(s => closeTab(s, tabId))}>×</button>
                </div>;
              })}
            </div>
            <div className="pane-controls">
              <button type="button" aria-label={'Opções do painel ' + (i + 1)} aria-expanded={menu === pane.id} onClick={() => setMenu(menu === pane.id ? null : pane.id)}>⋯</button>
              <button type="button" aria-label={expanded ? 'Restaurar divisões' : 'Expandir painel ' + (i + 1)} onClick={() => setExpanded(expanded ? null : pane.id)}>{expanded ? '⊟' : '□'}</button>
            </div>
          </header>
          {menu === pane.id && <div className="pane-menu" aria-label="Organizar painel">
            <button type="button" onClick={() => add('bible', pane.id)}>Adicionar Bíblia</button><button type="button" onClick={() => add('materials', pane.id)}>Adicionar Materiais</button>
            <button type="button" onClick={() => add('sermon-search', pane.id)}>Buscar pregações</button>
            <button type="button" onClick={() => add('extraction', pane.id)}>Baixar mídia</button>
            <button type="button" disabled={layout.panes.length >= 8} onClick={() => divide(pane, 'right')}>Dividir à direita</button><button type="button" disabled={layout.panes.length >= 8} onClick={() => divide(pane, 'bottom')}>Dividir abaixo</button>
            {pane.active && layout.panes.filter(p => p.pane.id !== pane.id).map(({ pane: target }, n) => <button type="button" key={target.id} onClick={() => { acceptDrop(pane.active!, target.id, 'tab'); setMenu(null); }}>Mover aba para painel {layout.panes.findIndex(p => p.pane.id === target.id) + 1}{n === 0 ? ' →' : ''}</button>)}
          </div>}
          {!pane.tabs.length && <div className="empty-pane"><h2>Seu espaço de estudo</h2><p>Adicione uma Bíblia ou encontre um material para começar.</p><button type="button" onClick={() => add('bible', pane.id)}>Adicionar Bíblia</button><button type="button" onClick={() => add('materials', pane.id)}>Adicionar Materiais</button></div>}
          {dragged && drop?.pane === pane.id && <div className={'dock-preview dock-' + drop.dock}><span>{drop.dock === 'tab' ? 'Abrir como aba aqui' : { left: 'À esquerda', right: 'À direita', top: 'Acima', bottom: 'Abaixo' }[drop.dock]}</span></div>}
        </section>;
      })}
      {/* Irmãos com identidade estável: mover/redimensionar não remonta o player. */}
      {state.tabs.map(tab => {
        const owner = layout.panes.find(p => p.pane.tabs.includes(tab.id)); if (!owner) return null;
        const visible = owner.pane.active === tab.id && (!single || owner.pane.id === single);
        const rect = single ? { x: 0, y: 0, width: 100, height: 100 } : owner.rect;
        return <section key={tab.id} role="tabpanel" id={'view-' + tab.id} aria-labelledby={'tab-' + tab.id} hidden={!visible} className="workspace-view" style={position(rect)}
          onFocusCapture={() => { if (state.focused !== owner.pane.id) update(s => ({ ...s, focused: owner.pane.id })); }}
          onPointerDown={() => { if (state.focused !== owner.pane.id) update(s => ({ ...s, focused: owner.pane.id })); }}>
          <div className={'workspace-content view-' + tab.kind}>{renderTab(tab, visible)}</div>
        </section>;
      })}
      {!single && layout.splits.map(({ split, rect }) => {
        const vertical = split.axis === 'columns';
        const style: CSSProperties = vertical ? { left: rect.x + rect.width * split.ratio + '%', top: rect.y + '%', height: rect.height + '%' } : { top: rect.y + rect.height * split.ratio + '%', left: rect.x + '%', width: rect.width + '%' };
        return <div key={split.id} role="separator" tabIndex={0} aria-label={vertical ? 'Redimensionar painéis lado a lado' : 'Redimensionar painéis acima e abaixo'} aria-orientation={vertical ? 'vertical' : 'horizontal'} aria-valuenow={Math.round(split.ratio * 100)} aria-valuemin={18} aria-valuemax={82}
          className={'workspace-divider divider-' + split.axis} style={style} onPointerDown={e => beginResize(e, split.id, rect, split.axis)}
          onKeyDown={e => {
            const lower = vertical ? 'ArrowLeft' : 'ArrowUp', upper = vertical ? 'ArrowRight' : 'ArrowDown';
            if ([lower, upper, 'Home', 'End', 'Enter'].includes(e.key)) { e.preventDefault(); update(s => resize(s, split.id, e.key === 'Home' ? .18 : e.key === 'End' ? .82 : e.key === 'Enter' ? .5 : split.ratio + (e.key === lower ? -.05 : .05))); }
          }} />;
      })}
    </main>
    <footer className="workspace-status"><span>● Local · funciona offline</span><span className="workspace-hint">Arraste as abas · ajuste as divisórias · F6 troca o painel</span>
      {playingTab && <button type="button" onClick={() => { const owner = panes(state.root).find(p => p.tabs.includes(playingTab.id)); if (owner) { update(s => activate(s, owner.id, playingTab.id)); setExpanded(null); } }}>▶ {playingTab.title}</button>}
      {storageError && <span role="status">Não foi possível salvar a disposição. Seu acervo está preservado.</span>}
    </footer>
  </div>;
}
