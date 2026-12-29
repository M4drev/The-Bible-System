export interface Address { bookId: string; chapter: number | null; verse: string | null }
export interface BibleReading { snapshot: string; canon: string; bookId: string; chapter: number; verse: string | null }
export interface ContextSelection {
  revision: string; contextId: string; startMs: number;
  passage: { book: string; chapter: number | null; verse: string | null };
}
export type StudyTab = { id: string; title: string } & (
  | { kind: 'bible'; address?: Address; reading?: BibleReading }
  | { kind: 'materials' }
  | { kind: 'extraction' }
  | { kind: 'sermon-search' }
  | { kind: 'context'; selection: ContextSelection }
);
export interface Pane { kind: 'pane'; id: string; tabs: string[]; active: string | null }
export interface Split { kind: 'split'; id: string; axis: 'columns' | 'rows'; ratio: number; first: Layout; second: Layout }
export type Layout = Pane | Split;
export interface Workspace { version: 1; root: Layout; tabs: StudyTab[]; focused: string; theme: 'dark' | 'light' }
export interface Rect { x: number; y: number; width: number; height: number }
export type Dock = 'tab' | 'left' | 'right' | 'top' | 'bottom';
export const MAX_PANES = 8;
export const MAX_TABS = 24;

export function initialWorkspace(): Workspace {
  return { version: 1, theme: 'dark', focused: 'pane-materials',
    root: { kind: 'split', id: 'split-initial', axis: 'columns', ratio: .30,
      first: { kind: 'pane', id: 'pane-bible', tabs: ['bible-initial'], active: 'bible-initial' },
      second: { kind: 'pane', id: 'pane-materials', tabs: ['materials-initial'], active: 'materials-initial' } },
    tabs: [{ id: 'bible-initial', title: 'Bíblia', kind: 'bible' }, { id: 'materials-initial', title: 'Materiais', kind: 'materials' }] };
}
export function panes(root: Layout): Pane[] {
  return root.kind === 'pane' ? [root] : [...panes(root.first), ...panes(root.second)];
}
function edit(root: Layout, id: string, update: (node: Layout) => Layout): Layout {
  if (root.id === id) return update(root);
  return root.kind === 'pane' ? root : { ...root, first: edit(root.first, id, update), second: edit(root.second, id, update) };
}
function removePane(root: Layout, id: string): Layout | null {
  if (root.kind === 'pane') return root.id === id ? null : root;
  const first = removePane(root.first, id), second = removePane(root.second, id);
  return first && second ? { ...root, first, second } : first ?? second;
}
export function activate(state: Workspace, pane: string, tab: string): Workspace {
  const found = panes(state.root).find(p => p.id === pane && p.tabs.includes(tab));
  if (!found) return state;
  return { ...state, focused: pane, root: edit(state.root, pane, () => ({ ...found, active: tab })) };
}
export function closeTab(state: Workspace, id: string): Workspace {
  const owner = panes(state.root).find(p => p.tabs.includes(id));
  if (!owner) return state;
  const tabs = owner.tabs.filter(t => t !== id);
  const replacement = tabs[Math.min(owner.tabs.indexOf(id), tabs.length - 1)] ?? null;
  let root = edit(state.root, owner.id, () => ({ ...owner, tabs, active: owner.active === id ? replacement : owner.active }));
  if (!tabs.length && panes(root).length > 1) root = removePane(root, owner.id) ?? root;
  return { ...state, root, tabs: state.tabs.filter(t => t.id !== id), focused: panes(root).some(p => p.id === state.focused) ? state.focused : panes(root)[0]!.id };
}
export function addTab(state: Workspace, tab: StudyTab, target: string): Workspace {
  const owner = panes(state.root).find(p => p.id === target);
  if (!owner || state.tabs.length >= MAX_TABS || state.tabs.some(t => t.id === tab.id)) return state;
  return { ...state, tabs: [...state.tabs, tab], focused: target,
    root: edit(state.root, target, () => ({ ...owner, tabs: [...owner.tabs, tab.id], active: tab.id })) };
}
export function splitTab(state: Workspace, tab: StudyTab, target: string, dock: Exclude<Dock, 'tab'>, paneId: string, splitId: string): Workspace {
  if (panes(state.root).length >= MAX_PANES || state.tabs.length >= MAX_TABS || state.tabs.some(t => t.id === tab.id)) return state;
  const owner = panes(state.root).find(p => p.id === target);
  if (!owner) return state;
  const next: Pane = { kind: 'pane', id: paneId, tabs: [tab.id], active: tab.id };
  const before = dock === 'left' || dock === 'top';
  return { ...state, focused: paneId, tabs: [...state.tabs, tab], root: edit(state.root, target, () => ({
    kind: 'split', id: splitId, axis: dock === 'left' || dock === 'right' ? 'columns' : 'rows', ratio: .5,
    first: before ? next : owner, second: before ? owner : next,
  })) };
}
export function moveTab(state: Workspace, id: string, target: string, dock: Dock, paneId: string, splitId: string, index?: number): Workspace {
  const source = panes(state.root).find(p => p.tabs.includes(id));
  const tab = state.tabs.find(t => t.id === id);
  if (!source || !tab || !panes(state.root).some(p => p.id === target)) return state;
  if (source.id === target && dock !== 'tab' && source.tabs.length === 1) return state;
  if (dock !== 'tab' && panes(state.root).length >= MAX_PANES) return state;
  if (source.id === target && dock === 'tab') {
    const tabs = source.tabs.filter(t => t !== id);
    tabs.splice(Math.max(0, Math.min(index ?? tabs.length, tabs.length)), 0, id);
    return { ...state, focused: target, root: edit(state.root, target, () => ({ ...source, tabs, active: id })) };
  }
  let next = closeTab(state, id);
  if (dock !== 'tab') return splitTab(next, tab, target, dock, paneId, splitId);
  next = addTab(next, tab, target);
  return index === undefined ? next : moveTab(next, id, target, 'tab', paneId, splitId, index);
}
export function resize(state: Workspace, id: string, ratio: number): Workspace {
  if (!Number.isFinite(ratio)) return state;
  return { ...state, root: edit(state.root, id, node => node.kind === 'split' ? { ...node, ratio: Math.max(.18, Math.min(.82, ratio)) } : node) };
}
export function geometry(root: Layout, rect: Rect = { x: 0, y: 0, width: 100, height: 100 }): { panes: { pane: Pane; rect: Rect }[]; splits: { split: Split; rect: Rect }[] } {
  if (root.kind === 'pane') return { panes: [{ pane: root, rect }], splits: [] };
  const horizontal = root.axis === 'columns';
  const a = horizontal ? { ...rect, width: rect.width * root.ratio } : { ...rect, height: rect.height * root.ratio };
  const b = horizontal ? { ...rect, x: rect.x + a.width, width: rect.width - a.width } : { ...rect, y: rect.y + a.height, height: rect.height - a.height };
  const first = geometry(root.first, a), second = geometry(root.second, b);
  return { panes: [...first.panes, ...second.panes], splits: [{ split: root, rect }, ...first.splits, ...second.splits] };
}

// Preferência local é uma fronteira de dados: IDs, relações e limites são conferidos.
export function parseWorkspace(input: unknown): Workspace | null {
  function object(x: unknown): x is Record<string, unknown> { return typeof x === 'object' && x !== null && !Array.isArray(x); }
  function text(x: unknown): x is string { return typeof x === 'string' && x.length > 0 && x.length <= 500; }
  function chapter(x: unknown): x is number | null { return x === null || typeof x === 'number' && Number.isSafeInteger(x) && x > 0; }
  function verse(x: unknown): x is string | null { return x === null || text(x); }
  const nodeIds = new Set<string>(), assigned = new Set<string>();
  let count = 0;
  function node(x: unknown, depth = 0): x is Layout {
    if (!object(x) || !text(x.id) || nodeIds.has(x.id) || depth > 8) return false;
    nodeIds.add(x.id);
    if (x.kind === 'split') return typeof x.ratio === 'number' && x.ratio >= .18 && x.ratio <= .82 &&
      (x.axis === 'rows' || x.axis === 'columns') && node(x.first, depth + 1) && node(x.second, depth + 1);
    if (x.kind !== 'pane' || ++count > MAX_PANES || !Array.isArray(x.tabs) || x.tabs.length > MAX_TABS) return false;
    for (const id of x.tabs) { if (!text(id) || assigned.has(id)) return false; assigned.add(id); }
    return x.active === null ? x.tabs.length === 0 : text(x.active) && x.tabs.includes(x.active);
  }
  function tab(x: unknown): x is StudyTab {
    if (!object(x) || !text(x.id) || !text(x.title)) return false;
    if (x.kind === 'materials' || x.kind === 'extraction' || x.kind === 'sermon-search') return true;
    if (x.kind === 'bible') return (x.address === undefined || object(x.address) && text(x.address.bookId) && chapter(x.address.chapter) && verse(x.address.verse)) &&
      (x.reading === undefined || object(x.reading) && text(x.reading.snapshot) && text(x.reading.canon) && text(x.reading.bookId) && typeof x.reading.chapter === 'number' && chapter(x.reading.chapter) && verse(x.reading.verse));
    if (x.kind !== 'context' || !object(x.selection)) return false;
    const s = x.selection;
    return text(s.revision) && text(s.contextId) && typeof s.startMs === 'number' && Number.isSafeInteger(s.startMs) && s.startMs >= 0 &&
      object(s.passage) && typeof s.passage.book === 'string' && s.passage.book.length <= 3 && chapter(s.passage.chapter) && verse(s.passage.verse);
  }
  if (!object(input) || input.version !== 1 || !text(input.focused) || !['dark', 'light'].includes(String(input.theme)) ||
    !node(input.root) || !Array.isArray(input.tabs) || input.tabs.length > MAX_TABS || !input.tabs.every(tab)) return null;
  const ids = new Set(input.tabs.map(t => t.id));
  if (ids.size !== input.tabs.length || ids.size !== assigned.size || [...ids].some(id => !assigned.has(id)) || !panes(input.root).some(p => p.id === input.focused)) return null;
  return { version: 1, root: input.root, focused: input.focused, theme: input.theme === 'light' ? 'light' : 'dark', tabs: input.tabs.map(t => t.kind === 'context' ? { id: t.id, kind: 'materials', title: 'Materiais' } : t.kind === 'extraction' ? { ...t, title: 'Baixar mídia' } : t.kind === 'sermon-search' ? { ...t, title: 'Buscar pregações' } : t) };
}
