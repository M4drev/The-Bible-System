import assert from 'node:assert/strict';
import { spawn, execFileSync } from 'node:child_process';
import { mkdirSync, mkdtempSync, rmSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join, resolve } from 'node:path';
import { setTimeout as delay } from 'node:timers/promises';
import { remote } from 'webdriverio';

const data = mkdtempSync(join(tmpdir(), 'tbs-workspace-'));
const pilot = process.env.TBS_MATERIAL_PILOT ?? join(data, 'synthetic-pilot');
if (!process.env.TBS_MATERIAL_PILOT) execFileSync('python3', ['tests/fixtures/create_material_pilot.py', '--output', pilot]);
const port = 4474, output = '/tmp/tbs-ux-evidence'; mkdirSync(output, { recursive: true });
if (process.env.TBS_OFFLINE === '1') {
  assert.deepEqual(JSON.parse(execFileSync('ip', ['-j', 'link'], { encoding: 'utf8' })).map(i => i.ifname), ['lo']);
  assert.equal(execFileSync('ip', ['route'], { encoding: 'utf8' }).trim(), '');
}
const driver = spawn('tauri-driver', ['--port', String(port), '--native-port', String(port + 1)], {
  env: { ...process.env, XDG_DATA_HOME: data, TBS_MATERIAL_PILOT: pilot }, stdio: ['ignore', 'ignore', 'inherit'],
});
let browser;
async function connect() {
  for (let i = 0; i < 60; i++) { try { if ((await fetch('http://127.0.0.1:' + port + '/status')).ok) break; } catch { /* inicializando */ } await delay(100); }
  return remote({ hostname: '127.0.0.1', port, path: '/', logLevel: 'error', connectionRetryCount: 0, connectionRetryTimeout: 30_000, waitforTimeout: 15_000, capabilities: { 'tauri:options': { application: resolve(process.env.TBS_BINARY ?? 'src-tauri/target/debug/the-bible-system') } } });
}
const visibleContext = '.workspace-view:not([hidden]) .material-context';
async function text(selector, expression) {
  await browser.waitUntil(async () => { for (const item of await browser.$$(selector)) if (expression.test(selector.endsWith(' h1') ? await item.getProperty('textContent') : await item.getText())) return true; return false; }, { timeoutMsg: 'Esperado ' + expression + ' em ' + selector });
}
async function click(selector) { const match = /^(.*?)\s+button(?:\[role=tab\])?(\*?=)(.*)$/.exec(selector); const element = match ? await (await browser.$(match[1])).$('button' + match[2] + match[3]) : await browser.$(selector); await element.scrollIntoView({ block: 'nearest', inline: 'nearest' }); await element.waitForClickable(); await element.click(); }
async function choose(scope, label, value) { const select = await browser.$(scope).$('label=' + label).$('select'); await select.waitForEnabled(); await select.selectByAttribute('value', value); }
async function currentMedia() { return browser.execute(() => { const m = document.querySelector('.workspace-view:not([hidden]) .material-context :is(audio,video)'); return { time: m?.currentTime, ready: m?.readyState, paused: m?.paused, error: m?.error?.code }; }); }
async function paneCount() { return (await browser.$$('.workspace-pane')).length; }
async function openMaterial() {
  const library = await browser.$('.material-library');
  await text('.library-material-title', /Material sintético/);
  assert.equal((await library.$$('.library-material')).length, 1, 'Áudio e vídeo da mesma fonte aparecem em um material.');
  assert.equal((await library.$$('.material-card')).length, 0);
  await click('.library-material');
  await text('.material-contents-heading h2', /Material sintético/);
  await text('.material-contents .material-card h3', /Convite à leitura/);
  await text('.material-contents .material-card h3', /Fechamento do mesmo material/);
  assert.equal((await library.$$('.material-contents .material-card')).length, 2);
  return library;
}
try {
  browser = await connect();
  await text('.offline-status', /Disponível offline/);
  if (process.env.TBS_WORKSPACE_NARROW === '1') {
    assert.ok(await browser.execute(() => innerWidth <= 400), 'Teste exige janela nativa estreita.');
    await (await browser.$('.pane-switcher select')).selectByAttribute('value', 'pane-materials');
    await openMaterial();
    await browser.execute(() => { document.documentElement.style.fontSize = '200%'; });
    assert.ok(await browser.execute(() => {
      const contents = document.querySelector('.material-contents');
      return contents.scrollWidth <= contents.clientWidth;
    }), 'Os contextos cabem na largura do painel com texto a 200%.');
    await browser.execute(() => { document.documentElement.style.removeProperty('font-size'); });
    await click('.material-contents .material-card:first-of-type button=Abrir contexto');
    await text(visibleContext + ' h1', /Convite à leitura/);
    await click('button[aria-label^="Fechar aba Convite à leitura"]');
    await (await browser.$('.pane-switcher select')).selectByAttribute('value', 'pane-bible');
    await choose('.bible-panel', 'Livro', 'JOS');
    await click('.bible-panel button=Materiais relacionados ↗');
    await (await browser.$$('.related-materials button'))[0].click();
    await text(visibleContext + ' h1', /Convite à leitura/);
    await browser.waitUntil(async () => (await currentMedia()).ready >= 1);
    assert.equal(await browser.$(visibleContext + ' .context-stacked').isExisting(), true);
    const normal = await browser.execute(() => {
      const stage = document.querySelector('.media-stage').getBoundingClientRect();
      const info = document.querySelector('.context-info-scroll').getBoundingClientRect();
      return { width: innerWidth, scrollWidth: document.documentElement.scrollWidth, areaWidth: document.querySelector('.workspace-area').clientWidth, stageHeight: stage.height, infoHeight: info.height };
    });
    assert.ok(normal.scrollWidth <= normal.width && normal.areaWidth <= normal.width && normal.stageHeight > 100 && normal.infoHeight > 80, JSON.stringify(normal));
    await browser.execute(() => { const media = document.querySelector('.material-context audio'); media.muted = true; void media.play(); });
    const initial = (await currentMedia()).time;
    await browser.waitUntil(async () => (await currentMedia()).time > initial + 1);
    await text('.media-captions', /\S/);
    await click(visibleContext + ' button[role=tab]=Passagens');
    const before = await browser.$('.media-stage').getLocation();
    await browser.execute(() => { const panel = document.querySelector('.context-info-scroll'); panel.scrollTop = panel.scrollHeight; });
    assert.deepEqual(await browser.$('.media-stage').getLocation(), before);
    await browser.saveScreenshot(join(output, 'workspace-context-380.png'));
    await browser.execute(() => { document.documentElement.style.fontSize = '200%'; });
    await delay(150);
    const enlarged = await browser.execute(() => ({ width: innerWidth, scrollWidth: document.documentElement.scrollWidth, areaWidth: document.querySelector('.workspace-area').clientWidth, stage: document.querySelector('.media-stage').getBoundingClientRect().height, infoTabs: document.querySelector('.context-tabs').getBoundingClientRect().height, infoHeight: document.querySelector('.context-info-scroll').clientHeight, captionTop: document.querySelector('.media-captions').getBoundingClientRect().top, stageTop: document.querySelector('.media-stage').getBoundingClientRect().top }));
    assert.ok(enlarged.scrollWidth <= enlarged.width && enlarged.areaWidth <= enlarged.width && enlarged.stage > 100 && enlarged.infoTabs > 30 && enlarged.infoHeight > 25 && enlarged.captionTop >= enlarged.stageTop, JSON.stringify(enlarged));
    await browser.saveScreenshot(join(output, 'workspace-context-380-200.png'));
    await browser.execute(() => { document.documentElement.style.removeProperty('font-size'); });
    await (await browser.$$(visibleContext + ' .reference-link'))[0].click();
    await text('.bible-panel .reader-notice', /Correspondência com a BLIVRE não verificada/);
    assert.equal(await browser.$(visibleContext).isExisting(), false);
    const playingTime = await browser.execute(() => document.querySelector('.material-context audio').currentTime);
    await browser.waitUntil(() => browser.execute(t => document.querySelector('.material-context audio').currentTime > t + 1, playingTime));
    await click('.workspace-status button');
    await text(visibleContext + ' h1', /Convite à leitura/);
    console.log('Tauri offline 380 px: navegação entre painéis, mídia fixa, retorno à Bíblia, reprodução em segundo plano e ampliação 200% aprovados.', normal, enlarged);
  } else {
  assert.equal(await paneCount(), 2);
  assert.equal(await browser.execute(() => document.documentElement.dataset.theme), 'dark');
  const library = await openMaterial();
  await click('.material-contents .material-card:first-of-type button=Abrir contexto');
  await text(visibleContext + ' h1', /Convite à leitura/);
  await click('button[aria-label^="Fechar aba Convite à leitura"]');
  await text('.material-contents .material-card h3', /Convite à leitura/);
  await click('.material-contents-heading button=← Voltar ao acervo');
  await text('.library-material-title', /Material sintético/);
  await library.$('button=Buscar conteúdos').click();
  await library.$('button=Buscar').waitForEnabled();
  await library.$('input[data-testid="material-query"]').setValue('ânimo');
  await library.$('button=Buscar').click();
  await text('.material-library .result-reason', /Encontrado na transcrição/);
  await library.$('button=Filtros').click();
  assert.equal(await library.$('label=Assunto').isExisting(), false);
  assert.equal(await library.$('button=Assuntos').isExisting(), false);
  await library.$('button=Professores').click();
  const teacherName = await (await library.$$('.hub-row h2'))[0].getText();
  assert.ok(teacherName);
  await (await library.$$('.hub-row button'))[0].click();
  await browser.waitUntil(async () => (await browser.$('.active-filter').getText()).includes(teacherName));
  console.log('Busca, filtro por professor e hub preservados; Assuntos removidos.');
  await choose('.bible-panel', 'Cânon', 'protestant'); await choose('.bible-panel', 'Livro', 'JOS');
  await click('.bible-panel button=Materiais relacionados ↗');
  await text('.related-materials', /Abrir contexto/);
  const related = (await browser.$$('.related-materials button'))[0]; await related.click();
  await text(visibleContext + ' h1', /Convite à leitura/);
  assert.equal(await (await browser.$(visibleContext)).$('button=Assuntos').isExisting(), false);
  assert.equal((await browser.$$('.material-context')).length, 1, 'Contexto abre em aba dedicada, sem cópia abaixo dos resultados.');
  await browser.waitUntil(async () => (await currentMedia()).ready >= 1, { timeoutMsg: 'Áudio não foi preparado automaticamente.' });
  await browser.execute(() => { const media = document.querySelector('.material-context audio'); window.__tbsPlayer = media; media.muted = true; void media.play(); });
  const beginning = (await currentMedia()).time;
  await browser.waitUntil(async () => (await currentMedia()).time > beginning + 1, { timeoutMsg: 'Reprodução real não avançou.' });
  await text('.media-captions', /\S/);
  const stream = await browser.$('.material-context audio').getAttribute('src');
  const range = await fetch(stream, { headers: { Range: 'bytes=0-15' } });
  assert.equal(range.status, 206); assert.equal(range.headers.get('content-length'), '16'); await range.arrayBuffer();
  await browser.execute(() => { const m = document.querySelector('.material-context audio'); m.pause(); m.currentTime = 104; });
  await browser.waitUntil(async () => Math.abs((await currentMedia()).time - 104) < 1);
  await browser.execute(() => { document.querySelector('.material-context audio').currentTime = 2; });
  await browser.waitUntil(async () => Math.abs((await currentMedia()).time - 2) < 1);
  await browser.execute(() => { void document.querySelector('.material-context audio').play(); });
  console.log('Áudio automático, legenda dentro da mídia e contexto dedicado aprovados.');
  const divider = (await browser.$$('[role=separator].workspace-divider'))[0];
  const beforeRatio = Number(await divider.getAttribute('aria-valuenow'));
  await divider.click(); await browser.keys('ArrowLeft');
  await browser.waitUntil(async () => Number(await divider.getAttribute('aria-valuenow')) < beforeRatio);
  const handle = await divider.getLocation(); const handleSize = await divider.getSize();
  const x = Math.round(handle.x + handleSize.width / 2), y = Math.round(handle.y + handleSize.height / 2);
  const keyboardRatio = Number(await divider.getAttribute('aria-valuenow'));
  await browser.performActions([{ type: 'pointer', id: 'resize', parameters: { pointerType: 'mouse' }, actions: [
    { type: 'pointerMove', duration: 0, origin: 'viewport', x, y }, { type: 'pointerDown', button: 0 },
    { type: 'pointerMove', duration: 250, origin: 'viewport', x: x - 30, y }, { type: 'pointerUp', button: 0 },
  ] }]); await browser.releaseActions();
  await browser.waitUntil(async () => Number(await divider.getAttribute('aria-valuenow')) < keyboardRatio);
  assert.equal(await browser.execute(() => window.__tbsPlayer === document.querySelector('.material-context audio')), true);
  const beforeScroll = await browser.execute(() => { const r = document.querySelector('.media-stage').getBoundingClientRect(); return { x: r.x, y: r.y }; });
  await click(visibleContext + ' button[role=tab]=' + 'Passagens');
  await browser.execute(() => { const panel = document.querySelector('.context-info-scroll'); panel.scrollTop = panel.scrollHeight; });
  const afterScroll = await browser.execute(() => { const r = document.querySelector('.media-stage').getBoundingClientRect(); return { x: r.x, y: r.y }; });
  assert.deepEqual(afterScroll, beforeScroll, 'A mídia permanece no mesmo lugar durante a rolagem das informações.');
  await click(visibleContext + ' button=Vídeo');
  await browser.waitUntil(() => browser.execute(() => document.querySelector('.material-context video')?.readyState >= 1));
  const videoInitial = (await currentMedia()).time;
  await browser.waitUntil(async () => (await currentMedia()).time > videoInitial + 1, { timeoutMsg: 'Alternar para vídeo não conservou a reprodução.' });
  assert.ok(videoInitial >= beginning - 1, 'Troca para vídeo conserva a posição, em vez de reiniciar.');
  assert.ok(await browser.execute(() => document.querySelector('.material-context video').videoWidth) > 0);
  await browser.execute(() => { window.__tbsPlayer = document.querySelector('.material-context video'); });
  await browser.saveScreenshot(join(output, 'workspace-context-wide.png'));
  console.log('Vídeo real, continuidade e mídia fixa ao consultar informações aprovados.');
  // Reabrir o mesmo contexto a partir da passagem volta ao endereço solicitado.
  await browser.execute(() => { const m = document.querySelector('.material-context video'); m.pause(); m.currentTime = 104; });
  await click('.bible-panel button=Materiais relacionados ↗');
  await (await browser.$$('.related-materials button'))[0].click();
  await browser.waitUntil(async () => (await currentMedia()).time < 5);
  assert.equal(await browser.execute(() => window.__tbsPlayer === document.querySelector('.material-context video')), true);
  await browser.execute(() => { void document.querySelector('.material-context video').play(); });
  // A leitura existente continua ao lado; uma segunda Bíblia tem estado independente.
  await click('.bible-panel .reader-header h1'); await click('button=＋ Bíblia');
  await browser.waitUntil(async () => (await browser.$$('.bible-panel')).length === 2);
  const bibles = await browser.$$('.bible-panel'); const second = bibles[1];
  const book = await second.$('label=Livro').$('select'); await book.waitForEnabled(); await book.selectByAttribute('value', 'GEN');
  await browser.waitUntil(async () => /Gênesis 1/.test(await second.$('.reading-header h2').getText()));
  assert.equal(await bibles[0].$('label=Livro').$('select').getValue(), 'JOS');
  await click('button=Dividir painel'); await browser.waitUntil(async () => await paneCount() === 3);
  assert.equal(await browser.execute(() => window.__tbsPlayer === document.querySelector('.material-context video')), true);
  assert.equal((await browser.$$('.bible-panel .reader-error')).length, 0, 'Duplicar a Bíblia restaura sua passagem.');
  // Mover por menu cobre também teclado, sem depender de arrastar.
  await click('button[aria-label="Opções do painel 3"]');
  await click('.pane-menu button*=Mover aba para painel 1');
  await browser.waitUntil(async () => await browser.$(visibleContext).isDisplayed());
  assert.equal(await browser.execute(() => window.__tbsPlayer === document.querySelector('.material-context video')), true);
  const owner = await browser.execute(() => {
    const contextTab = [...document.querySelectorAll('.pane-tab')].find(t => t.querySelector('.tab-kind')?.textContent === '▷');
    const event = new DragEvent('dragstart', { bubbles: true, dataTransfer: new DataTransfer() }); window.__tbsDrag = event.dataTransfer; contextTab.dispatchEvent(event); return contextTab.querySelector('[role=tab]').id;
  });
  await browser.waitUntil(async () => (await browser.$('.study-workspace')).getAttribute('class').then(s => s.includes('is-dragging')));
  await browser.execute(() => { const p = [...document.querySelectorAll('.workspace-pane')].at(-1), r = p.getBoundingClientRect(); p.dispatchEvent(new DragEvent('dragover', { bubbles: true, cancelable: true, dataTransfer: window.__tbsDrag, clientX: r.right - 15, clientY: r.top + r.height / 2 })); });
  await browser.waitUntil(async () => await browser.$('.dock-preview').isExisting());
  await browser.execute(() => { const p = [...document.querySelectorAll('.workspace-pane')].at(-1); p.dispatchEvent(new DragEvent('drop', { bubbles: true, cancelable: true, dataTransfer: window.__tbsDrag })); });
  await browser.waitUntil(async () => await paneCount() === 4);
  assert.equal(await browser.execute(() => window.__tbsPlayer === document.querySelector('.material-context video')), true, 'Mover a aba não remonta o elemento de mídia.');
  await browser.execute(id => document.getElementById(id).closest('.pane-tab').dispatchEvent(new DragEvent('dragend', { bubbles: true })), owner);
  await click('button[aria-label="Usar tema claro"]');
  await browser.waitUntil(() => browser.execute(() => document.documentElement.dataset.theme === 'light'));
  assert.equal(await browser.execute(() => window.__tbsPlayer === document.querySelector('.material-context video')), true);
  const closeLabel = await browser.execute(() => document.querySelector('.material-context').closest('.workspace-view').getAttribute('aria-labelledby'));
  const tabTitle = await browser.$('#' + closeLabel).getAttribute('title');
  // Feedback continua disponível na aba Passagens e persiste no banco local.
  await click(visibleContext + ' button[role=tab]=Passagens');
  const review = (await browser.$$(visibleContext + ' .personal-review summary'))[0]; await review.click();
  const approve = (await (await browser.$(visibleContext)).$$('button=Aprovar correspondência'))[0]; await approve.click();
  await text(visibleContext + ' .personal-review', /Aprovado por você/);
  await click(visibleContext + ' .personal-review[open] button=Não corresponde');
  await text(visibleContext + ' .personal-review', /Você indicou que não corresponde/);
  await click(visibleContext + ' .personal-review[open] button=Desfazer avaliação');
  await browser.waitUntil(async () => !/Aprovado por você|Você indicou/.test(await browser.$(visibleContext + ' .personal-review[open]').getText()));
  await click(visibleContext + ' .personal-review[open] button=Aprovar correspondência');
  await text(visibleContext + ' .personal-review', /Aprovado por você/);
  await (await browser.$$(visibleContext + ' .reference-link'))[0].click();
  await text('.bible-panel .reader-notice', /Correspondência com a BLIVRE não verificada/);
  await click('#' + closeLabel);
  await click(visibleContext + ' button[role=tab]=Transcrição');
  const transcriptFirst = await (await browser.$$(visibleContext + ' .material-cue'))[0].getText();
  await click(visibleContext + ' button=Continuar →');
  await browser.waitUntil(async () => await (await browser.$$(visibleContext + ' .material-cue'))[0].getText() !== transcriptFirst);
  await click(visibleContext + ' button=← Texto anterior');
  await browser.waitUntil(async () => await (await browser.$$(visibleContext + ' .material-cue'))[0].getText() === transcriptFirst);
  await click(visibleContext + ' button[role=tab]=Marcações');
  await choose(visibleContext, 'Tipo de marcação', 'testimony');
  await text(visibleContext + ' .mark-list', /Relato\/testemunho/);
  await (await browser.$$(visibleContext + ' .mark-list button'))[0].click();
  await text(visibleContext + ' h2', /Transcrição completa/);
  // Comparação abre outra área dedicada e pode ser fechada sem afetar a original.
  await click('[role=tab][title="Materiais"]');
  const compare = (await library.$$('button=Comparar ao lado'))[0]; await compare.click();
  await browser.waitUntil(async () => (await browser.$$('.material-context')).length === 2);
  const comparisonTab = await browser.execute(() => [...document.querySelectorAll('.material-context')].at(-1).closest('.workspace-view').getAttribute('aria-labelledby'));
  await click('.workspace-pane.is-focused .pane-controls button:last-child');
  await click('.pane-tab:has(#' + comparisonTab + ') .tab-close');
  await click('.workspace-pane:not([hidden]) button[aria-label="Restaurar divisões"]');
  await browser.waitUntil(async () => (await browser.$$('.material-context')).length === 1);
  await click('#' + closeLabel);
  const persistedPanes = await paneCount(); await delay(400);
  await browser.deleteSession(); browser = await connect();
  await browser.waitUntil(async () => await paneCount() === persistedPanes);
  await browser.waitUntil(() => browser.execute(() => document.documentElement.dataset.theme === 'light'));
  await text(visibleContext + ' h1', /Convite à leitura/);
  await browser.waitUntil(async () => (await currentMedia()).ready >= 1);
  assert.equal((await currentMedia()).paused, true, 'Reabrir não inicia som automaticamente.');
  await click(visibleContext + ' button[role=tab]=Passagens');
  await text(visibleContext + ' .personal-review', /Aprovado por você/);
  await click('button[aria-label="Fechar aba ' + tabTitle + '"]');
  await browser.waitUntil(async () => (await browser.$$('.material-context')).length === 0);
  console.log('Tauri offline: abas, divisões, arraste, resize, Bíblias independentes, persistência, temas e fechamento aprovados.');
  }
} catch (error) {
  if (browser) { console.error(await browser.execute(() => document.body.innerText.slice(-1800)).catch(() => 'Sem DOM')); await browser.saveScreenshot(join(output, 'failure.png')).catch(() => {}); }
  throw error;
} finally {
  if (browser) await browser.deleteSession().catch(() => {});
  driver.kill('SIGTERM'); await delay(500); rmSync(data, { recursive: true, force: true });
}
