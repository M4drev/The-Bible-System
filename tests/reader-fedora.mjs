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

async function connect(binary = application) {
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
    capabilities: { 'tauri:options': { application: binary } },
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
  const submit = await browser.$('.bible-panel button[type="submit"]');
  await submit.waitForEnabled();
  await submit.click();
}

async function clickReading(browser, selector) {
  const control = await browser.$(selector);
  await control.scrollIntoView({ block: 'nearest', inline: 'nearest' });
  await control.waitForClickable();
  const point = await browser.execute(element => {
    const rect = element.getBoundingClientRect();
    const x = Math.round(rect.left + rect.width / 2), y = Math.round(rect.top + rect.height / 2);
    return { x, y, accessible: element.contains(document.elementFromPoint(x, y)) };
  }, control);
  assert.ok(point.accessible, 'Controle de leitura encoberto: ' + selector + ' ' + JSON.stringify(point));
  await browser.performActions([{ type: 'pointer', id: 'reader-mouse', parameters: { pointerType: 'mouse' }, actions: [
    { type: 'pointerMove', duration: 0, origin: 'viewport', x: point.x, y: point.y },
    { type: 'pointerDown', button: 0 }, { type: 'pointerUp', button: 0 },
  ] }]); await browser.releaseActions();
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
  assert.equal((await browser.$('label=Edição').$$('option')).length, 1);
  assert.equal(await browser.$('button=＋ Bíblia').isExisting(), true);
  assert.equal(await browser.$('button=＋ Materiais').isExisting(), true);
  timing.aberturaComInstalacaoMs = Math.round(performance.now() - before);
  assert.equal(await browser.$('label=Cânon').$('select').getValue(), 'protestant');

  await browser.keys('Tab');
  assert.equal(await browser.execute(() => document.activeElement?.className), 'skip-link');
  await browser.keys('Enter');
  assert.equal(await browser.execute(() => document.activeElement?.id), 'study-area');
  await browser.keys('F6');
  assert.match(await browser.execute(() => document.activeElement?.id), /^pane-/);

  await choose(browser, 'Cânon', 'catholic');
  await choose(browser, 'Livro', 'TOB');
  await text(browser, '.reader-notice', /livro está indisponível/);
  const opening = performance.now();
  await choose(browser, 'Livro', 'GEN');
  await text(browser, '#chapter-title', /^Gênesis 1$/);
  timing.aberturaCapituloMs = Math.round(performance.now() - opening);
  assert.equal(await browser.$('.bible-panel').$('button*=Anterior').isEnabled(), false);

  await browser.$('.bible-panel').$('button=Materiais relacionados ↗').click();
  await text(browser, '.related-materials', /Nenhum material local/);
  await browser.$('.bible-panel').$('button=Leitura').click();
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

  assert.equal((await browser.$('label=Edição').$$('option')).length, 1);
  await choose(browser, 'Livro', 'EST');
  await text(browser, '#chapter-title', /Ester 1/);
  await choose(browser, 'Cânon', 'protestant');
  await text(browser, '#chapter-title', /Ester 1/);
  await choose(browser, 'Livro', 'GEN');
  await text(browser, '#chapter-title', /^Gênesis 1$/);
  await choose(browser, 'Capítulo', '2');
  await text(browser, '#chapter-title', /^Gênesis 2$/);
  await clickReading(browser, 'button[aria-label="Aumentar fonte"]');
  await browser.$('.reading-size-22').waitForExist();
  await browser.$('button[aria-label="Aumentar fonte"]').waitForEnabled();
  await clickReading(browser, '.credits summary');
  await text(browser, '.credits pre', /Bíblia Livre/);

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
      [getComputedStyle(document.querySelector('.workspace-toolbar')).color, getComputedStyle(document.querySelector('.workspace-toolbar')).backgroundColor],
    ];
    const contrast = pairs.map(([a, b]) => {
      const [lighter, darker] = [luminance(a), luminance(b)].sort((x, y) => y - x);
      return (lighter + 0.05) / (darker + 0.05);
    });
    const rects = [...document.querySelectorAll('.reader-selectors select, .reader-search button, .font-controls button')]
      .map((control) => [control.getBoundingClientRect().width, control.getBoundingClientRect().height]);
    return { contrast, rects };
  });
  assert.ok(a11y.contrast.every((value) => value >= 4.5), JSON.stringify(a11y.contrast));
  assert.ok(a11y.rects.every(([width, height]) => width >= 36 && height >= 36), JSON.stringify(a11y.rects));
  timing.contraste = a11y.contrast.map((value) => Number(value.toFixed(2)));
  await browser.setWindowSize(380, 720);
  if (await browser.execute(() => window.innerWidth > 400)) {
    assert.ok(process.env.TBS_NARROW_BINARY, 'O WebDriver não redimensionou a janela. Informe TBS_NARROW_BINARY com o mesmo aplicativo compilado com janela inicial de 380 px.');
    await browser.deleteSession();
    browser = await connect(resolve(process.env.TBS_NARROW_BINARY));
    await text(browser, '#chapter-title', /^Gênesis 2$/);
  }
  await browser.waitUntil(async () => await browser.execute(() => window.innerWidth <= 400));
  const bibleTab = await browser.$('#tab-bible-initial');
  await bibleTab.click();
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
      readingHeight: document.querySelector('.reading').getBoundingClientRect().height,
      areaWidth: document.querySelector('.workspace-area').clientWidth,
    };
    document.querySelector('.reading').scrollIntoView({ block: 'start' });
    const box = document.querySelector('.reading').getBoundingClientRect(), frame = document.querySelector('.workspace-content').getBoundingClientRect();
    result.visibleReadingHeight = Math.max(0, Math.min(box.bottom, frame.bottom) - Math.max(box.top, frame.top));
    root.style.removeProperty('font-size');
    return result;
  });
  assert.equal(enlarged.textSize, '44px');
  assert.ok(enlarged.readingHeight > 120 && enlarged.visibleReadingHeight > 120 && enlarged.areaWidth <= enlarged.width, JSON.stringify(enlarged));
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
  await clickReading(browser, '.credits summary');
  await text(browser, '.credits pre', /Bíblia Livre/);
  await clickReading(browser, '.reading .reader-pagination button.primary');
  await text(browser, '#chapter-title', /^Gênesis 3$/);
  assert.equal(await browser.execute(() => document.activeElement?.id), 'chapter-title');
  await clickReading(browser, '.reading .reader-pagination button:first-child');
  await text(browser, '#chapter-title', /^Gênesis 2$/);
  await submit(browser, 'Deus');
  await text(browser, '.search-results', /Deus/i);
  await browser.deleteSession();
  browser = undefined;
  const sqlite = (sql) => execFileSync('sqlite3', [installDb, sql], { encoding: 'utf8' });
  sqlite(`UPDATE reading_preferences SET value = '{"location":null,"fontSize":21}'`);
  browser = await connect();
  await text(browser, '.reader-notice', /preferências salvas estão inválidas/);
  assert.equal(await browser.$('label=Cânon').$('select').getValue(), 'protestant');
  await text(browser, '#chapter-title', /^Gênesis 2$/); // Posição válida da aba independe das preferências nativas corrompidas.
  await browser.deleteSession();
  browser = undefined;
  sqlite(`UPDATE reading_preferences SET value =
      '{"location":{"snapshot":"fixture:ausente","canon":"protestant","bookId":"GEN","chapter":1},"fontSize":22}'`);
  browser = await connect();
  await text(browser, '.reader-notice', /passagem salva está indisponível/);
  await text(browser, '#chapter-title', /^Gênesis 2$/);
  await choose(browser, 'Cânon', 'protestant');
  sqlite('DROP TABLE verse_search');
  await submit(browser, 'Deus');
  await text(browser, '[role="alert"]', /Não foi possível buscar no acervo local/);
  assert.equal(await browser.$('.search-results').isExisting(), false);
  console.log(JSON.stringify(timing, null, 2));
} catch (error) {
  if (browser) {
    await browser.saveScreenshot('/tmp/tbs-ux-evidence/reader-failure.png').catch(() => {});
    console.error(await browser.execute(() => document.body.innerText.slice(-1200)).catch(() => 'Sem DOM'));
  }
  throw error;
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
