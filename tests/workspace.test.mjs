import assert from 'node:assert/strict';
import { test } from 'node:test';
import { activate, addTab, closeTab, geometry, initialWorkspace, moveTab, panes, parseWorkspace, resize, splitTab } from '../src/features/workspace/domain/workspace.ts';

test('abrir, dividir, mover e fechar preserva conteúdos e elimina painéis vazios', () => {
  let state = initialWorkspace();
  const context = { id: 'context-1', title: 'Estudo', kind: 'context', selection: { revision: 'rev-1', contextId: 'ctx-1', startMs: 6000, passage: { book: 'JOS', chapter: 1, verse: '9' } } };
  state = addTab(state, context, 'pane-materials');
  assert.equal(panes(state.root)[1].active, context.id);
  state = moveTab(state, context.id, 'pane-bible', 'bottom', 'pane-study', 'split-study');
  assert.equal(panes(state.root).length, 3);
  assert.equal(state.tabs.find(t => t.id === context.id), context);
  state = closeTab(state, 'materials-initial');
  assert.equal(panes(state.root).length, 2);
  state = moveTab(state, context.id, 'pane-bible', 'tab', 'unused', 'unused');
  assert.equal(panes(state.root).length, 1);
  assert.deepEqual(panes(state.root)[0].tabs, ['bible-initial', 'context-1']);
  state = closeTab(closeTab(state, 'context-1'), 'bible-initial');
  assert.equal(state.tabs.length, 0);
  assert.equal(panes(state.root).length, 1);
  assert.ok(parseWorkspace(state));
});

test('redimensionamento tem limites e a geometria cobre a área sem sobreposições', () => {
  let state = initialWorkspace();
  state = resize(state, 'split-initial', 2);
  assert.equal(state.root.ratio, .82);
  state = resize(state, 'split-initial', -2);
  assert.equal(state.root.ratio, .18);
  state = splitTab(state, { id: 'extra', kind: 'bible', title: 'Comparação' }, 'pane-materials', 'bottom', 'pane-extra', 'split-extra');
  const boxes = geometry(state.root).panes.map(p => p.rect);
  assert.equal(boxes.reduce((sum, r) => sum + r.width * r.height, 0), 10000);
  assert.equal(geometry(state.root).splits.length, 2);
  assert.equal(resize(state, 'split-initial', NaN), state);
});

test('preferências inválidas não reconstituem referências inexistentes ou painéis sem controle', () => {
  const original = initialWorkspace();
  assert.deepEqual(parseWorkspace(JSON.parse(JSON.stringify(original))), original);
  for (const mutate of [s => s.root.first.tabs.push('missing'), s => s.root.second.tabs.push('bible-initial'), s => s.root.ratio = 0, s => s.root.first.active = 'missing', s => s.focused = 'missing', s => s.tabs.push({ id: 'injected', kind: 'script', title: 'Incompatível' })]) {
    const broken = structuredClone(original); mutate(broken); assert.equal(parseWorkspace(broken), null);
  }
});

test('sequência de rearranjos mantém IDs e propriedade única de cada aba', () => {
  let state = initialWorkspace();
  for (let i = 0; i < 100; i++) {
    const all = panes(state.root), first = all[0];
    if (i % 4 === 0) state = addTab(state, { kind: 'bible', id: 'new-' + i, title: 'Bíblia' }, first.id);
    else if (i % 4 === 1 && state.tabs.length) state = moveTab(state, state.tabs[0].id, all.at(-1).id, 'tab', 'unused', 'unused', 0);
    else if (i % 4 === 2 && state.tabs.length > 2) state = closeTab(state, state.tabs.at(-1).id);
    else if (first.active) state = activate(state, first.id, first.active);
    assert.ok(parseWorkspace(state), 'Disposição inválida na operação ' + i);
  }
});

test('aba de extração pode ser movida e restaurada sem perder sua identidade', () => {
  const tab = { id: 'extraction', kind: 'extraction', title: 'Baixar mídia' };
  let state = addTab(initialWorkspace(), tab, 'pane-materials');
  state = moveTab(state, tab.id, 'pane-bible', 'bottom', 'pane-extraction', 'split-extraction');
  assert.equal(state.tabs.find(t => t.id === tab.id), tab);
  assert.deepEqual(parseWorkspace(JSON.parse(JSON.stringify(state))), state);
  assert.ok(parseWorkspace(closeTab(state, tab.id)));
});

test('aba de busca em pregações pode ser movida e restaurada sem perder sua identidade', () => {
  const tab = { id: 'sermon-search-1', kind: 'sermon-search', title: 'Buscar pregações' };
  let state = addTab(initialWorkspace(), tab, 'pane-materials');
  state = moveTab(state, tab.id, 'pane-bible', 'bottom', 'pane-rag', 'split-rag');
  assert.equal(state.tabs.find(t => t.id === tab.id), tab);
  assert.deepEqual(parseWorkspace(JSON.parse(JSON.stringify(state))), state);
  assert.ok(parseWorkspace(closeTab(state, tab.id)));
});

test('restaurar um contexto antigo abre Materiais e preserva o painel e a Bíblia', () => {
  const legacy = addTab(initialWorkspace(), { id: 'legacy', title: 'Contexto antigo', kind: 'context',
    selection: { revision: 'r', contextId: 'c', startMs: 900, passage: { book: 'GEN', chapter: 2, verse: '1' } } }, 'pane-materials');
  const restored = parseWorkspace(legacy);
  assert.deepEqual(restored.root, legacy.root);
  assert.deepEqual(restored.tabs.find(t => t.id === 'legacy'), { id: 'legacy', title: 'Materiais', kind: 'materials' });
  assert.deepEqual(restored.tabs[0], legacy.tabs[0]);
});
