import { useCallback, useEffect, useState } from 'react';
import { BibleReader } from '@/features/bible/ui/BibleReader';
import { MaterialLibrary, RelatedMaterials } from '@/features/materials/ui/MaterialLibrary';
import { MaterialContextPanel } from '@/features/materials/ui/MaterialContextPanel';
import { StudyWorkspace } from '@/features/workspace/ui/StudyWorkspace';
import { activate, addTab, initialWorkspace, panes, splitTab } from '@/features/workspace/domain/workspace';
import type { BibleReading, StudyTab } from '@/features/workspace/domain/workspace';
import type { SearchHit, Target } from '@/features/materials/domain/material';
import { tauriBibleRepository } from '@/infrastructure/sqlite/TauriBibleRepository';
import { tauriMaterialRepository } from '@/infrastructure/sqlite/TauriMaterialRepository';
import { browserWorkspaceStorage } from '@/infrastructure/workspace/BrowserWorkspaceStorage';

export function App() {
  const [workspace, setWorkspace] = useState(() => browserWorkspaceStorage.load() ?? initialWorkspace());
  const [playing, setPlaying] = useState<string | null>(null), [storageError, setStorageError] = useState(false);
  useEffect(() => {
    function save() { try { browserWorkspaceStorage.save(workspace); } catch { setStorageError(true); } }
    const timer = setTimeout(save, 250);
    window.addEventListener('pagehide', save);
    document.documentElement.dataset.theme = workspace.theme;
    return () => { clearTimeout(timer); window.removeEventListener('pagehide', save); };
  }, [workspace]);
  const update = useCallback((change: (state: typeof workspace) => typeof workspace) => setWorkspace(change), []);

  function openContext(hit: SearchHit, sourceId: string, beside = false) {
    const selection = { revision: hit.revision, contextId: hit.context.id, startMs: hit.start_ms, passage: hit.passage };
    const tab: StudyTab = { id: crypto.randomUUID(), kind: 'context', title: hit.context.title, selection };
    const paneId = crypto.randomUUID(), splitId = crypto.randomUUID();
    update(state => {
      const all = panes(state.root);
      const owner = all.find(p => p.tabs.includes(sourceId)) ?? all[0]!;
      const existing = state.tabs.find(t => t.kind === 'context' && t.selection.revision === selection.revision && t.selection.contextId === selection.contextId);
      if (existing && !beside) {
        const target = all.find(p => p.tabs.includes(existing.id))!;
        return { ...activate(state, target.id, existing.id), tabs: state.tabs.map(t => t.id === existing.id ? { ...tab, id: existing.id } : t) };
      }
      const source = state.tabs.find(t => t.id === sourceId);
      if (beside) {
        const contextPane = all.find(p => p.tabs.some(id => state.tabs.some(t => t.id === id && t.kind === 'context')));
        return splitTab(state, tab, contextPane?.id ?? owner.id, 'right', paneId, splitId);
      }
      if (source?.kind !== 'bible') return addTab(state, tab, owner.id);
      const other = all.find(p => p.id !== owner.id);
      return other ? addTab(state, tab, other.id) : splitTab(state, tab, owner.id, 'right', paneId, splitId);
    });
  }
  function openBible(target: Target, sourceId: string) {
    const address = { bookId: target.book_id, chapter: target.start?.chapter ?? null, verse: target.start?.verse ?? null };
    const id = crypto.randomUUID(), paneId = crypto.randomUUID(), splitId = crypto.randomUUID();
    update(state => {
      const all = panes(state.root), existing = state.tabs.find(t => t.kind === 'bible');
      if (existing) {
        const owner = all.find(p => p.tabs.includes(existing.id))!;
        return { ...activate(state, owner.id, existing.id), tabs: state.tabs.map(t => t.id === existing.id && t.kind === 'bible' ? { ...t, address } : t) };
      }
      const owner = all.find(p => p.tabs.includes(sourceId)) ?? all[0]!;
      const tab: StudyTab = { id, kind: 'bible', title: 'Bíblia', address };
      const other = all.find(p => p.id !== owner.id);
      return other ? addTab(state, tab, other.id) : splitTab(state, tab, owner.id, 'right', paneId, splitId);
    });
  }
  function rememberReading(id: string, reading: BibleReading, title: string) {
    update(state => {
      const tab = state.tabs.find(t => t.id === id);
      if (!tab || tab.kind !== 'bible' || tab.title === title && JSON.stringify(tab.reading) === JSON.stringify(reading)) return state;
      return { ...state, tabs: state.tabs.map(t => t.id === id && t.kind === 'bible' ? { ...t, title, reading } : t) };
    });
  }
  return <StudyWorkspace state={workspace} update={update} playing={playing} storageError={storageError} renderTab={(tab, visible) => {
    if (tab.kind === 'materials') return <MaterialLibrary repository={tauriMaterialRepository} onOpen={(hit, beside) => openContext(hit, tab.id, beside)} />;
    if (tab.kind === 'context') return <MaterialContextPanel repository={tauriMaterialRepository} selection={tab.selection} active={visible}
      onBible={target => openBible(target, tab.id)} onPlayback={value => setPlaying(current => value ? tab.id : current === tab.id ? null : current)} />;
    return <BibleReader repository={tauriBibleRepository} embedded panelId={tab.id === 'bible-initial' ? '' : tab.id + '-'} {...(tab.address ? { address: tab.address } : {})} {...(tab.reading ? { initialReading: tab.reading } : {})}
      onReadingChange={(reading, title) => rememberReading(tab.id, reading, title)}
      related={(book, chapter, verse, returnToReading) => <RelatedMaterials key={book + chapter + verse} repository={tauriMaterialRepository} book={book} chapter={chapter} verse={verse} onOpen={hit => { returnToReading(); openContext(hit, tab.id); }} />} />;
  }} />;
}
