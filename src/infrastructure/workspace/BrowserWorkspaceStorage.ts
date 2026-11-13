import type { WorkspaceStorage } from '@/features/workspace/application/ports/WorkspaceStorage';
import { parseWorkspace } from '@/features/workspace/domain/workspace';
const KEY = 'tbs.study-workspace.v1';
export const browserWorkspaceStorage: WorkspaceStorage = {
  load() {
    try { const text = localStorage.getItem(KEY); return text && text.length < 100_000 ? parseWorkspace(JSON.parse(text)) : null; }
    catch { return null; }
  },
  save(value) {
    const tabs = value.tabs.map(tab => {
      if (tab.kind !== 'bible' || !tab.reading) return tab;
      const { address: _request, ...saved } = tab;
      void _request;
      return saved;
    });
    localStorage.setItem(KEY, JSON.stringify({ ...value, tabs }));
  },
};
