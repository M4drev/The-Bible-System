import assert from 'node:assert/strict';
import { spawn } from 'node:child_process';
import { mkdirSync, mkdtempSync, readFileSync, readdirSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join, resolve } from 'node:path';
import { setTimeout as delay } from 'node:timers/promises';
import { remote } from 'webdriverio';

const data = mkdtempSync(join(tmpdir(), 'tbs-extraction-'));
const output = '/tmp/tbs-extraction-evidence'; mkdirSync(output, { recursive: true });
const fixture = process.env.TBS_EXTRACTION_FIXTURE === '1';
const wrapper = join(data, 'fixture-python');
if (fixture) writeFileSync(wrapper, '#!/usr/bin/python3\nimport runpy\nrunpy.run_path(' + JSON.stringify(resolve('tests/fixtures/extraction_service.py')) + ', run_name="__main__")\n', { mode: 0o755 });
const driver = spawn('tauri-driver', ['--port', '4484', '--native-port', '4485'], {
  env: { ...process.env, XDG_DATA_HOME: data, ...(fixture ? { TBS_EXTRACTION_PYTHON: wrapper } : {}) }, stdio: ['ignore', 'ignore', 'inherit'],
});
let browser;
async function element(selector) { const match = /^(.*?)\s+button=(.*)$/.exec(selector); return match ? (await browser.$(match[1])).$('button=' + match[2]) : browser.$(selector); }
async function click(selector) { const e = await element(selector); await browser.execute(el => el.scrollIntoView({ block: 'nearest' }), e); await e.waitForClickable(); await e.click(); }
async function text(selector, expression) { await browser.waitUntil(async () => expression.test(await browser.$(selector).getText()), { timeoutMsg: 'Esperado ' + expression + ' em ' + selector }); }
async function openExtraction() {
  const button = await element('.workspace-actions button=Baixar mídia');
  if (await button.isDisplayed()) await click('.workspace-actions button=Baixar mídia');
  else { await click('.workspace-pane.is-focused .pane-controls button:first-child'); await click('.pane-menu button=Baixar mídia'); }
}
async function input(label, value) { const id = await browser.$('.material-extraction').$('label=' + label).getAttribute('for'); const field = await browser.$('[id="' + id + '"]'); await field.setValue(value); }
const manifests = root => readdirSync(root, { withFileTypes: true }).flatMap(f => f.isDirectory() ? manifests(join(root, f.name)) : f.name === 'manifest.json' ? [join(root, f.name)] : []);
try {
  for (let i = 0; i < 60; i++) { try { if ((await fetch('http://127.0.0.1:4484/status')).ok) break; } catch { /* inicializando */ } await delay(100); }
  browser = await remote({ hostname: '127.0.0.1', port: 4484, path: '/', logLevel: 'error', connectionRetryCount: 0, connectionRetryTimeout: 30_000, waitforTimeout: 15_000, capabilities: { 'tauri:options': { application: resolve(process.env.TBS_BINARY ?? 'src-tauri/target/debug/the-bible-system') } } });
  console.log('Abrindo aba de extração');
  await openExtraction();
  await (await element('.material-extraction button=Consultar links e formatos')).waitForEnabled();
  await text('.material-extraction [role=status]', /Cole os links e consulte os formatos/);
  await text('.material-extraction', /Português \(Brasil\)/);
  await openExtraction();
  assert.equal((await browser.$$('.material-extraction')).length, 1, 'Abrir de novo ativa a mesma aba');
  const audio = await browser.$('.material-extraction').$('label=Áudio').$('select');
  assert.equal((await audio.$$('option')).length, 7);
  assert.equal(await audio.getValue(), 'MP3 192 kbps');
  const video = await browser.$('.material-extraction').$('label=Vídeo').$('select');
  assert.equal((await video.$$('option')).length, 6);
  assert.equal(await video.getValue(), 'Até 720p');
  await video.selectByVisibleText('Não baixar vídeo');
  await input('Pasta de destino', join(data, 'downloads'));
  const links = await browser.$('.material-extraction textarea');
  await links.setValue('https://example.test/nao-youtube');
  await click('.material-extraction button=Consultar links e formatos');
  await text('.material-extraction [role=alert]', /link válido/);
  assert.equal(await browser.$('.extraction-local').isExisting(), false, 'A seção de preparação manual foi removida');
  await text('.material-extraction', /Legendas VTT/);
  if (fixture) {
    await links.setValue('https://youtube.com/playlist?list=PL123456789012 https://youtu.be/BaW_jenozKc');
    await click('.material-extraction button=Consultar links e formatos');
    await text('.extraction-selection', /2 de 2 vídeos selecionados/);
    await click('.extraction-selection button=Desmarcar todos');
    await (await browser.$$('.extraction-entries input'))[0].click();
    await click('.extraction-selection button=Continuar com seleção');
    await text('.extraction-summary', /Espaço livre no destino/);
    assert.equal(manifests(data).length, 0, 'Preparar não baixa');
    await click('.material-extraction button=Baixar arquivos');
    await text('.material-extraction [role=status]', /1 completo\(s\)/);
    assert.equal(manifests(data).length, 1);
    const manifest = JSON.parse(readFileSync(manifests(data)[0], 'utf8'));
    assert.deepEqual(manifest.transcript_language_policy, ['pt-BR']);
    assert.deepEqual([...new Set(manifest.files.filter(f => f.kind === 'transcript').map(f => f.language))], ['pt-BR', 'pt-orig']);
    const sources = manifest.files.filter(f => f.representation === 'source');
    assert.equal(sources.length, 2);
    assert.ok(manifest.files.some(f => f.kind === 'audio') && !manifest.files.some(f => f.kind === 'video'));
    assert.ok(manifest.files.every(f => !f.path.includes('.readable.')));
    assert.equal(sources.find(f => f.language === 'pt-orig').language_selection.basis, 'video_language');
    assert.deepEqual([...new Set(manifest.files.filter(f => f.kind === 'transcript').map(f => f.track_kind))], ['published', 'automatic']);
    // Cancelar seleção e reabrir a aba não deixa o processo anterior ativo.
    await click('.material-extraction button=Consultar links e formatos');
    await text('.extraction-selection', /2 de 2/);
    await click('.material-extraction button=Cancelar operação');
    await text('.material-extraction [role=status]', /cancelada/);
  }
  await browser.saveScreenshot(join(output, fixture ? 'fixture.png' : 'native.png'));
  await click('button[aria-label="Fechar aba Baixar mídia"]');
  assert.equal((await browser.$$('.material-extraction')).length, 0);
  await openExtraction();
  await (await element('.material-extraction button=Consultar links e formatos')).waitForEnabled();
  await text('.material-extraction [role=status]', /Cole os links e consulte os formatos/);
  if (process.env.TBS_EXTRACTION_NARROW === '1') {
    assert.ok(await browser.execute(() => innerWidth <= 400));
    await browser.execute(() => { document.documentElement.style.fontSize = '200%'; });
    assert.ok(await browser.execute(() => document.documentElement.scrollWidth <= innerWidth + 1), 'Sem overflow horizontal a 200%');
    await browser.saveScreenshot(join(output, 'narrow.png'));
  }
  await browser.saveScreenshot(join(output, fixture ? 'fixture-ready.png' : 'native-ready.png'));
  console.log('Extração Tauri: ' + (fixture ? 'playlist, estimativa, download sintético, pt-BR, cancelamento, ' : '') + 'protocolo real, faixas VTT originais, integridade, ausência da seção manual, fechamento e reabertura aprovados.');
} catch (error) {
  if (browser) { console.error(await browser.execute(() => document.body.innerText.slice(-2000)).catch(() => 'Sem DOM')); await browser.saveScreenshot(join(output, 'failure.png')).catch(() => {}); }
  throw error;
} finally {
  if (browser) await browser.deleteSession().catch(() => {});
  driver.kill('SIGTERM'); await delay(500); rmSync(data, { recursive: true, force: true });
}
