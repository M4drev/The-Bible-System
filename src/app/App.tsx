import { useCallback, useEffect, useRef, useState } from 'react';
import { BibleReader } from '@/features/bible/ui/BibleReader';
import { ClipStudio } from '@/features/clips/ui/ClipStudio';
import type { ClipJumpRequest } from '@/features/clips/application/LocalMaterials';
import { tauriLocalMaterials } from '@/infrastructure/media/TauriLocalMaterials';
import { StudyWorkspace } from '@/features/workspace/ui/StudyWorkspace';
import { activate, addTab, initialWorkspace, panes } from '@/features/workspace/domain/workspace';
import type { BibleReading, StudyTab } from '@/features/workspace/domain/workspace';
import { tauriBibleRepository } from '@/infrastructure/sqlite/TauriBibleRepository';
import { browserWorkspaceStorage } from '@/infrastructure/workspace/BrowserWorkspaceStorage';
import { MaterialExtraction } from '@/features/extraction/ui/MaterialExtraction';
import { tauriMaterialExtractor } from '@/infrastructure/extraction/TauriMaterialExtractor';
import { SermonSearch, type OpenCitedExcerptRequest } from '@/features/sermon-search/ui/SermonSearch';
import { tauriSermonSearchClient } from '@/infrastructure/sermon-search/TauriSermonSearchClient';

export function App() {
  const [workspace, setWorkspace] = useState(() => browserWorkspaceStorage.load() ?? initialWorkspace());
  const [storageError, setStorageError] = useState(false);
  const [clipJump, setClipJump] = useState<{ targetTabId: string; request: ClipJumpRequest } | null>(null);
  const jumpSeq = useRef(0);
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

  function openCitedExcerpt(sourceTabId: string, excerpt: OpenCitedExcerptRequest) {
    const requestId = ++jumpSeq.current;
    const request: ClipJumpRequest = {
      requestId,
      videoId: excerpt.videoId,
      videoTitle: excerpt.videoTitle,
      startSec: excerpt.startSec,
      endSec: excerpt.endSec,
    };
    const allPanes = panes(workspace.root);
    const sourcePane = allPanes.find(p => p.tabs.includes(sourceTabId));
    const materialTabs = workspace.tabs.filter(t => t.kind === 'materials');
    const siblingMaterial = materialTabs.find(t => {
      const owner = allPanes.find(p => p.tabs.includes(t.id));
      return owner && owner.id !== sourcePane?.id;
    });
    const chosenExisting = siblingMaterial ?? materialTabs[0];
    if (chosenExisting) {
      const owner = allPanes.find(p => p.tabs.includes(chosenExisting.id));
      if (owner) {
        setWorkspace(state => activate(state, owner.id, chosenExisting.id));
      }
      setClipJump({ targetTabId: chosenExisting.id, request });
      return;
    }
    const newTab: StudyTab = { id: crypto.randomUUID(), kind: 'materials', title: 'Materiais' };
    const siblingPane = allPanes.find(p => p.id !== sourcePane?.id);
    const targetPaneId = siblingPane?.id ?? sourcePane?.id ?? workspace.focused;
    setWorkspace(state => addTab(state, newTab, targetPaneId));
    setClipJump({ targetTabId: newTab.id, request });
  }

  return <StudyWorkspace state={workspace} update={update} playing={null} storageError={storageError} renderTab={(tab) => {
    if (tab.kind === 'extraction') return <MaterialExtraction extractor={tauriMaterialExtractor} />;
    if (tab.kind === 'sermon-search') {
      return <SermonSearch client={tauriSermonSearchClient} onOpenExcerpt={excerpt => openCitedExcerpt(tab.id, excerpt)} />;
    }
    if (tab.kind !== 'bible') {
      const jump = clipJump?.targetTabId === tab.id ? clipJump.request : undefined;
      return <ClipStudio service={tauriLocalMaterials} {...(jump ? { jumpRequest: jump } : {})} />;
    }
    return <BibleReader repository={tauriBibleRepository} embedded panelId={tab.id === 'bible-initial' ? '' : tab.id + '-'} {...(tab.address ? { address: tab.address } : {})} {...(tab.reading ? { initialReading: tab.reading } : {})}
      onReadingChange={(reading, title) => rememberReading(tab.id, reading, title)}
      />;
  }} />;
}
