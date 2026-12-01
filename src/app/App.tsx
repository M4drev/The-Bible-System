import { useCallback, useEffect, useState } from 'react';
import { BibleReader } from '@/features/bible/ui/BibleReader';
import { ClipStudio } from '@/features/clips/ui/ClipStudio';
import { tauriLocalMaterials } from '@/infrastructure/media/TauriLocalMaterials';
import { StudyWorkspace } from '@/features/workspace/ui/StudyWorkspace';
import { initialWorkspace } from '@/features/workspace/domain/workspace';
import type { BibleReading } from '@/features/workspace/domain/workspace';
import { tauriBibleRepository } from '@/infrastructure/sqlite/TauriBibleRepository';
import { browserWorkspaceStorage } from '@/infrastructure/workspace/BrowserWorkspaceStorage';
import { MaterialExtraction } from '@/features/extraction/ui/MaterialExtraction';
import { tauriMaterialExtractor } from '@/infrastructure/extraction/TauriMaterialExtractor';

export function App() {
  const [workspace, setWorkspace] = useState(() => browserWorkspaceStorage.load() ?? initialWorkspace());
  const [storageError, setStorageError] = useState(false);
  useEffect(() => {
    function save() { try { browserWorkspaceStorage.save(workspace); } catch { setStorageError(true); } }
    const timer = setTimeout(save, 250);
    window.addEventListener('pagehide', save);
    document.documentElement.dataset.theme = workspace.theme;
    return () => { clearTimeout(timer); window.removeEventListener('pagehide', save); };
  }, [workspace]);
  const update = useCallback((change: (state: typeof workspace) => typeof workspace) => setWorkspace(change), []);

  function rememberReading(id: string, reading: BibleReading, title: string) {
    update(state => {
      const tab = state.tabs.find(t => t.id === id);
      if (!tab || tab.kind !== 'bible' || tab.title === title && JSON.stringify(tab.reading) === JSON.stringify(reading)) return state;
      return { ...state, tabs: state.tabs.map(t => t.id === id && t.kind === 'bible' ? { ...t, title, reading } : t) };
    });
  }
  return <StudyWorkspace state={workspace} update={update} playing={null} storageError={storageError} renderTab={(tab) => {
    if (tab.kind === 'extraction') return <MaterialExtraction extractor={tauriMaterialExtractor} />;
    if (tab.kind !== 'bible') return <ClipStudio service={tauriLocalMaterials} />;
    return <BibleReader repository={tauriBibleRepository} embedded panelId={tab.id === 'bible-initial' ? '' : tab.id + '-'} {...(tab.address ? { address: tab.address } : {})} {...(tab.reading ? { initialReading: tab.reading } : {})}
      onReadingChange={(reading, title) => rememberReading(tab.id, reading, title)}
      />;
  }} />;
}
