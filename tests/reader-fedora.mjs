import assert from 'node:assert/strict';
import { spawn, execFileSync } from 'node:child_process';
import { once } from 'node:events';
import { mkdtempSync, readdirSync, readFileSync, rmSync, statSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join, resolve } from 'node:path';
import { setTimeout as delay } from 'node:timers/promises';
import { remote } from 'webdriverio';

const port = Number(process.env.TBS_DRIVER_PORT ?? 4444);
const nativeDriver = process.env.TBS_WEBKIT_DRIVER;
const application = resolve(process.env.TBS_BINARY ?? 'src-tauri/target/debug/the-bible-system');
const data = mkdtempSync(join(tmpdir(), 'tbs-fedora-'));
const installDb = join(data, 'org.thebiblesystem.app', 'library.sqlite3');
const before = performance.now();

if (process.env.TBS_OFFLINE === '1') {
  const interfaces = JSON.parse(execFileSync('ip', ['-j', 'link'], { encoding: 'utf8' }));
  assert.deepEqual(interfaces.map(({ ifname }) => ifname), ['lo']);
  assert.equal(execFileSync('ip', ['route'], { encoding: 'utf8' }).trim(), '');
  console.log('Namespace sem rede externa, com loopback para o WebDriver.');
}

const driver = spawn('tauri-driver', [
  '--port', String(port), '--native-port', String(port + 1),
  ...(nativeDriver ? ['--native-driver', nativeDriver] : []),
], { env: { ...process.env, XDG_DATA_HOME: data }, stdio: ['ignore', 'ignore', 'inherit'] });
const stopped = new Promise((resolve) => {
  driver.once('error', resolve);
  driver.once('exit', (code, signal) => resolve(new Error('tauri-driver encerrou (' + (signal ?? code) + ').')));
});

async function connect() {
  const deadline = performance.now() + 10_000;
  while (performance.now() < deadline) {
    const status = await Promise.race([
      fetch('http://127.0.0.1:' + port + '/status', { signal: AbortSignal.timeout(500) }).then((response) => response.ok, () => false),
      stopped,
    ]);
    if (status instanceof Error) throw status;
    if (status) break;
    await delay(100);
  }
  return remote({
    hostname: '127.0.0.1', port, path: '/', logLevel: 'error',
    connectionRetryCount: 0, connectionRetryTimeout: 25_000, waitforTimeout: 12_000,
    capabilities: { 'tauri:options': { application } },
  });
}

async function text(browser, selector, pattern) {
  await browser.waitUntil(async () => {
    const element = await browser.$(selector);
    return (await element.isExisting()) && pattern.test(await element.getText());
  }, { timeoutMsg: 'Texto não encontrado em ' + selector + ' (' + pattern + ')' });
}

async function choose(browser, label, value) {
  const select = await browser.$('label=' + label).$('select');
  await select.waitForEnabled();
  await select.selectByAttribute('value', value);
}

async function submit(browser, query) {
  const input = await browser.$('#reader-search-query');
  await input.waitForEnabled();
  await input.setValue(query);
  const submit = await browser.$('button[type="submit"]');
  await submit.waitForEnabled();
  await submit.click();
}

function rss() {
  const processes = [];
  for (const pid of readdirSync('/proc').filter((name) => /^\d+$/.test(name))) {
    try {
      const status = readFileSync('/proc/' + pid + '/status', 'utf8');
      processes.push({
        pid: Number(pid),
        parent: Number(status.match(/^PPid:\s+(\d+)/m)?.[1]),
        name: status.match(/^Name:\s+(\S+)/m)?.[1],
        kib: Number(status.match(/^VmRSS:\s+(\d+)/m)?.[1] ?? 0),
      });
    } catch (error) {
      if (!['ENOENT', 'EACCES', 'ESRCH'].includes(error.code)) throw error;
    }
  }
  function descendants(parent) {
    const children = processes.filter((process) => process.parent === parent);
    return children.flatMap((child) => [child, ...descendants(child.pid)]);
  }
  return descendants(driver.pid).filter(({ name }) => name?.startsWith('the-bible-') || (name?.startsWith('WebKit') && name !== 'WebKitWebDriver'));
}

const timing = {};
let browser;
try {
  browser = await connect();
  await text(browser, '.offline-status', /Disponível offline/);
  timing.aberturaComInstalacaoMs = Math.round(performance.now() - before);
  assert.equal(await browser.$('label=Cânon').$('select').getValue(), '');

  await browser.keys('Tab');
  assert.equal(await browser.execute(() => document.activeElement?.className), 'skip-link');
  await browser.keys('Enter');
  assert.equal(await browser.execute(() => document.activeElement?.id), 'main-content');
  await browser.keys('Tab');
  assert.equal(await browser.execute(() => document.activeElement?.closest('label')?.firstChild?.textContent), 'Edição');

  await choose(browser, 'Cânon', 'catholic');
  await choose(browser, 'Livro', 'TOB');
  await text(browser, '.reader-notice', /livro está indisponível/);
  const opening = performance.now();
  await choose(browser, 'Livro', 'GEN');
  await text(browser, '#chapter-title', /^Gênesis 1$/);
  timing.aberturaCapituloMs = Math.round(performance.now() - opening);
  assert.equal(await browser.$('button*=Anterior').isEnabled(), false);

  const materials = await browser.$('.materials summary');
  const materialDetails = await browser.$('.materials details');
  const wasOpen = await materialDetails.getAttribute('open') !== null;
  if (wasOpen) await materials.click();
  await materials.click();
  await text(browser, '.materials p:last-child', /Nenhum material local/);
  await materials.click();
  assert.equal(await materialDetails.getAttribute('open'), null);
  await text(browser, '#chapter-title', /^Gênesis 1$/);

  const searching = performance.now();
  await submit(browser, 'CÉUS, DEUS!');
  await text(browser, '.search-results li:first-child strong', /^Gênesis 1:1$/);
  timing.buscaMs = Math.round(performance.now() - searching);
  assert.equal((await browser.$$('.search-results li')).length, 20);
  await browser.$('button=Próxima página').click();
  await text(browser, 'section p[role="status"]', /Página 2/);
  await browser.$('button=Página anterior').click();
  await text(browser, 'section p[role="status"]', /Página 1/);
  await browser.$('.search-results li:first-child button').click();
  await text(browser, '.verse-target', /princípio/);
  assert.equal(await browser.execute(() => document.activeElement?.className), 'verse-target');
  await browser.$('button=Voltar aos resultados da busca').click();
  await text(browser, '.search-results li:first-child strong', /^Gênesis 1:1$/);
  await submit(browser, '?!*');
  await text(browser, 'section p[role="status"]', /ao menos uma palavra/);
  await submit(browser, 'inexistente123 OR céus*');
  await text(browser, 'section p[role="status"]', /Nenhum versículo/);
  await browser.$('button=Voltar à leitura').click();

  const bpm = await browser.$('label=Edição').$('option*=BPM').getAttribute('value');
  await choose(browser, 'Edição', bpm);
  await text(browser, '.reader-notice', /correspondência entre as edições é desconhecida/);
  await text(browser, '.reading-edition', /BLIVRE/);
  await choose(browser, 'Livro', 'TOB');
  await text(browser, '#chapter-title', /Tobit 1/);
  await text(browser, '.edition-notice', /Rascunho em revisão/);
  await choose(browser, 'Livro', 'EST');
  await text(browser, '#chapter-title', /Ester/);
  await choose(browser, 'Cânon', 'protestant');
  await text(browser, '.reader-notice', /outro texto para este livro/);
  await choose(browser, 'Livro', 'GEN');
  await text(browser, '#chapter-title', /^Gênesis 1$/);
  await choose(browser, 'Capítulo', '2');
  await text(browser, '#chapter-title', /^Gênesis 2$/);
  await browser.$('button[aria-label="Aumentar fonte"]').click();
  await browser.$('.reading-size-22').waitForExist();
  await browser.$('button[aria-label="Aumentar fonte"]').waitForEnabled();
  await browser.$('.credits summary').click();
  await text(browser, '.credits pre', /Rascunho em revisão/);

  const a11y = await browser.execute(() => {
    const element = document.querySelector('.reader-search button');
    const button = getComputedStyle(element);
    const color = (value) => value.match(/\d+/g).slice(0, 3).map(Number);
    const luminance = (value) => color(value).map((x) => {
      const c = x / 255;
      return c <= 0.04045 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4;
    }).reduce((result, c, index) => result + c * [0.2126, 0.7152, 0.0722][index], 0);
    const pairs = [
      [button.color, button.backgroundColor],
      [getComputedStyle(document.querySelector('.reading-edition')).color, getComputedStyle(document.documentElement).backgroundColor],
      [getComputedStyle(document.querySelector('.app-sidebar')).color, getComputedStyle(document.querySelector('.app-sidebar')).backgroundColor],
    ];
    const contrast = pairs.map(([a, b]) => {
      const [lighter, darker] = [luminance(a), luminance(b)].sort((x, y) => y - x);
      return (lighter + 0.05) / (darker + 0.05);
    });
    const rects = [...document.querySelectorAll('.reader-selectors select, .reader-search button, .font-controls button, .materials summary')]
      .map((control) => [control.getBoundingClientRect().width, control.getBoundingClientRect().height]);
    return { contrast, rects };
  });
  assert.ok(a11y.contrast.every((value) => value >= 4.5), JSON.stringify(a11y.contrast));
  assert.ok(a11y.rects.every(([width, height]) => width >= 44 && height >= 44), JSON.stringify(a11y.rects));
  timing.contraste = a11y.contrast.map((value) => Number(value.toFixed(2)));
  await browser.setWindowSize(380, 720);
  await browser.waitUntil(async () => await browser.execute(() => window.innerWidth <= 400));
  const reflow = await browser.execute(() => {
    const viewport = document.documentElement;
    const selectors = document.querySelector('.reader-selectors');
    return {
      width: viewport.clientWidth, scrollWidth: viewport.scrollWidth,
      columns: getComputedStyle(selectors).gridTemplateColumns.split(' ').length,
    };
  });
  assert.equal(reflow.columns, 2);
  assert.ok(reflow.scrollWidth <= reflow.width, JSON.stringify(reflow));
  const enlarged = await browser.execute(() => {
    const root = document.documentElement;
    root.style.fontSize = '200%';
    const result = {
      width: root.clientWidth, scrollWidth: root.scrollWidth,
      textSize: getComputedStyle(document.querySelector('.reading-text')).fontSize,
    };
    root.style.removeProperty('font-size');
    return result;
  });
  assert.equal(enlarged.textSize, '44px');
  assert.ok(enlarged.scrollWidth <= enlarged.width, JSON.stringify(enlarged));
  timing.reflow = { ...reflow, enlarged };
  await browser.setWindowSize(1100, 760);
  timing.rssKiB = rss();
  assert.ok(timing.rssKiB.some(({ name }) => name.startsWith('the-bible-')));
  timing.sqliteBytes = statSync(installDb).size;

  await browser.deleteSession();
  browser = undefined;
  const reopen = performance.now();
  browser = await connect();
  await text(browser, '#chapter-title', /^Gênesis 2$/);
  timing.reaberturaMs = Math.round(performance.now() - reopen);
  assert.equal(await browser.$('.reading-size-22').isExisting(), true);
  await browser.$('.credits summary').click();
  await text(browser, '.credits pre', /Bíblia Portuguesa Mundial/);
  await browser.$('button*=Próximo').click();
  await text(browser, '#chapter-title', /^Gênesis 3$/);
  assert.equal(await browser.execute(() => document.activeElement?.id), 'chapter-title');
  await browser.$('button*=Anterior').click();
  await text(browser, '#chapter-title', /^Gênesis 2$/);
  await submit(browser, 'Deus');
  await text(browser, '.search-results', /Deus/i);
  await browser.deleteSession();
  browser = undefined;
  const sqlite = (sql) => execFileSync('sqlite3', [installDb, sql], { encoding: 'utf8' });
  sqlite(`UPDATE reading_preferences SET value = '{"location":null,"fontSize":21}'`);
  browser = await connect();
  await text(browser, '.reader-notice', /preferências salvas estão inválidas/);
  assert.equal(await browser.$('label=Cânon').$('select').getValue(), '');
  await browser.deleteSession();
  browser = undefined;
  sqlite(`UPDATE reading_preferences SET value =
      '{"location":{"snapshot":"fixture:ausente","canon":"protestant","bookId":"GEN","chapter":1},"fontSize":22}'`);
  browser = await connect();
  await text(browser, '.reader-notice', /passagem salva está indisponível/);
  assert.equal(await browser.$('#chapter-title').isExisting(), false);
  await choose(browser, 'Cânon', 'protestant');
  sqlite('DROP TABLE verse_search');
  await submit(browser, 'Deus');
  await text(browser, '[role="alert"]', /Não foi possível buscar no acervo local/);
  assert.equal(await browser.$('.search-results').isExisting(), false);
  console.log(JSON.stringify(timing, null, 2));
} finally {
  try {
    if (browser) await browser.deleteSession();
  } finally {
    if (driver.exitCode === null && driver.signalCode === null && driver.pid) {
      const exited = once(driver, 'exit');
      driver.kill();
      await exited;
    }
    rmSync(data, { recursive: true, force: true });
  }
}
