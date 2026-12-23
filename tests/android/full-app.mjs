import assert from 'node:assert/strict';
import { spawn, execFileSync } from 'node:child_process';
import { createWriteStream } from 'node:fs';
import { createServer } from 'node:net';
import { setTimeout as delay } from 'node:timers/promises';
import { remote } from 'webdriverio';

const serial = process.env.TBS_ANDROID_SERIAL;
assert.ok(serial, 'Defina TBS_ANDROID_SERIAL com o identificador do aparelho autorizado.');
const packageName = process.env.TBS_ANDROID_PACKAGE ?? 'org.thebiblesystem.app.preview';
const tools = process.env.TBS_ANDROID_TOOLS ?? '/tmp/tbs-android-tools';
const adbPort = process.env.TBS_ADB_PORT ?? '5038';
const adb = (...args) => execFileSync(tools + '/sdk/platform-tools/adb', ['-P', adbPort, '-s', serial, ...args], { encoding: 'utf8' }).trim();
const port = await new Promise((resolve, reject) => {
  const server = createServer();
  server.once('error', reject);
  server.listen(0, '127.0.0.1', () => {
    const address = server.address();
    assert.ok(address && typeof address !== 'string');
    server.close(() => resolve(address.port));
  });
});
const log = createWriteStream('/tmp/tbs-android/full-app-appium.log');
const server = spawn(tools + '/appium/node_modules/.bin/appium', ['--address', '127.0.0.1', '--port', String(port), '--log-level', 'info'], {
  env: { ...process.env, APPIUM_HOME: process.env.APPIUM_HOME ?? tools + '/appium-home' }, stdio: ['ignore', 'pipe', 'pipe'],
});
server.stdout.pipe(log); server.stderr.pipe(log);
let driver, socket, forwardedPort;
const pending = new Map();
let sequence = 0;

function cdp(method, params = {}) {
  const id = ++sequence;
  return new Promise((resolve, reject) => {
    const timeout = setTimeout(() => { pending.delete(id); reject(new Error('DevTools não respondeu: ' + method)); }, 15000);
    pending.set(id, { resolve, reject, timeout });
    socket.send(JSON.stringify({ id, method, params }));
  });
}
async function evaluate(fn, ...args) {
  const result = await cdp('Runtime.evaluate', {
    expression: '(' + fn.toString() + ')(' + args.map(arg => JSON.stringify(arg)).join(',') + ')',
    returnByValue: true, awaitPromise: true,
  });
  if (result.exceptionDetails) throw new Error(JSON.stringify(result.exceptionDetails));
  return result.result.value;
}
async function tap(selector) {
  assert.equal(await driver.getCurrentPackage(), packageName, 'Tocar somente no aplicativo autorizado.');
  let box;
  await driver.waitUntil(async () => {
    box = await evaluate(target => {
      const node = document.querySelector(target);
      if (!node || node.disabled) return null;
      let r = node.getBoundingClientRect();
      if (r.y < 0 || r.bottom > innerHeight || r.x < 0 || r.right > innerWidth) { node.scrollIntoView({ block: 'center', inline: 'nearest' }); r = node.getBoundingClientRect(); }
      if (!r.width || !r.height) return null;
      return { x: r.x + r.width / 2, y: r.y + r.height / 2, width: innerWidth, full: !!document.fullscreenElement };
    }, selector);
    return !!box;
  }, { timeoutMsg: 'O controle não ficou pronto: ' + selector });
  let bounds;
  if (box.full) bounds = await driver.getWindowRect();
  else {
    const webview = await driver.$('//android.webkit.WebView[not(ancestor::android.webkit.WebView)]');
    bounds = { ...await webview.getLocation(), ...await webview.getSize() };
  }
  const scale = bounds.width / box.width;
  await driver.performActions([{ type: 'pointer', id: 'tap', parameters: { pointerType: 'touch' }, actions: [
    { type: 'pointerMove', duration: 0, x: Math.round(bounds.x + box.x * scale), y: Math.round(bounds.y + box.y * scale) },
    { type: 'pointerDown', button: 0 }, { type: 'pause', duration: 60 }, { type: 'pointerUp', button: 0 },
  ] }]);
  await driver.releaseActions();
}

async function choose(selector, value) {
  await driver.waitUntil(() => evaluate(target => !!document.querySelector(target), selector));
  await evaluate((target, next) => {
    const node = document.querySelector(target);
    if (!node) throw new Error('Controle ausente: ' + target);
    node.value = next;
    node.dispatchEvent(new Event('change', { bubbles: true }));
  }, selector, value);
}
async function tapText(text, selector = 'button') {
  await evaluate((label, target) => {
    document.querySelectorAll('[data-tbs-test-target]').forEach(n => n.removeAttribute('data-tbs-test-target'));
    const node = [...document.querySelectorAll(target)].find(n => n.textContent.trim() === label && n.getBoundingClientRect().width);
    if (!node) throw new Error('Controle ausente: ' + label);
    node.dataset.tbsTestTarget = 'current';
  }, text, selector);
  await tap('[data-tbs-test-target="current"]');
}

async function fill(selector, value) {
  await evaluate((target, next) => {
    const node = document.querySelector(target);
    if (!node) throw new Error('Campo ausente: ' + target);
    const prototype = node instanceof HTMLTextAreaElement ? HTMLTextAreaElement.prototype : HTMLInputElement.prototype;
    Object.getOwnPropertyDescriptor(prototype, 'value').set.call(node, next);
    node.dispatchEvent(new Event('input', { bubbles: true }));
  }, selector, value);
}
async function selectTree(subfolder) {
  await driver.waitUntil(async () => /documentsui/.test(await driver.getCurrentPackage()));
  let folder = await driver.$('android=new UiSelector().text("TBS-Teste")');
  await folder.waitForExist();
  if (!await folder.isExisting()) folder = await driver.$('android=new UiScrollable(new UiSelector().scrollable(true)).scrollIntoView(new UiSelector().text("TBS-Teste"))');
  await folder.waitForExist(); await folder.click();
  if (subfolder) {
    const child = await driver.$('android=new UiSelector().text("' + subfolder + '")');
    await child.waitForExist(); await child.click();
  }
  const select = await driver.$('id=android:id/button1');
  await select.waitForEnabled(); await select.click();
  const allow = await driver.$('android=new UiSelector().resourceId("android:id/button1").textMatches("(?i)allow|permitir")');
  await driver.waitUntil(async () => await driver.getCurrentPackage() === packageName || await allow.isExisting());
  if (await allow.isExisting()) await allow.click();
  await driver.waitUntil(async () => await driver.getCurrentPackage() === packageName);
}
async function materialFlow() {
  await tap('#tab-materials-initial');
  await tap('.clip-studio header button');
  await selectTree('Material');
  await driver.waitUntil(() => evaluate(() => !!document.querySelector('.clip-studio video') || !!document.querySelector('.clip-studio [role=alert]')), { timeout: 90000 });
  assert.equal(await evaluate(() => document.querySelector('.clip-studio [role=alert]')?.textContent ?? ''), '');
  await driver.waitUntil(() => evaluate(() => document.querySelector('.clip-studio video')?.readyState >= 2 && document.querySelector('.clip-studio video').textTracks[0]?.cues?.length > 15));
  await evaluate(() => { const video = document.querySelector('.clip-studio video'); video.pause(); video.currentTime = 1.8; });
  await driver.waitUntil(() => evaluate(() => document.querySelector('.clip-preview-caption').textContent.includes('permite')));
  await tap('button[aria-label="Reproduzir"]');
  await driver.waitUntil(() => evaluate(() => !document.querySelector('video').paused));
  await tap('button[aria-label="Pausar"]');
  await tap('button[aria-label="Tela cheia"]');
  await driver.waitUntil(async () => await driver.getOrientation() === 'LANDSCAPE' && await evaluate(() => !!document.fullscreenElement && innerWidth > innerHeight));
  await driver.saveScreenshot('/tmp/tbs-m32-full-player-landscape.png');
  await driver.back();
  await driver.waitUntil(async () => await driver.getOrientation() === 'PORTRAIT' && await evaluate(() => !document.fullscreenElement));
  console.log('M32: material SAF com vídeo, legendas e tela cheia horizontal reproduzido.');
  await fill('.clip-mark:first-of-type input', '00:00.500');
  await fill('.clip-mark:nth-of-type(2) input', '00:03.500');
  await fill('.clip-composition textarea', 'Pratique o que aprende.');
  await tapText('Prévia do corte', '.clip-editor button');
  await driver.waitUntil(() => evaluate(() => !!document.querySelector('.clip-preview-frame') || !!document.querySelector('.clip-studio [role=alert]')), { timeout: 90000 });
  assert.equal(await evaluate(() => document.querySelector('.clip-studio [role=alert]')?.textContent ?? ''), '');
  await driver.saveScreenshot('/tmp/tbs-m32-clip-preview.png');
  await tapText('Exportar MP4 com legenda', '.clip-editor button');
  await driver.waitUntil(() => evaluate(() => !!document.querySelector('.clip-render-progress')));
  console.log('M32: renderização com progresso iniciada.');
  await driver.waitUntil(() => evaluate(() => [...document.querySelectorAll('.clip-studio [role=status]')].some(n => n.textContent.includes('Corte salvo')) || !!document.querySelector('.clip-studio [role=alert]')), { timeout: 300000, interval: 1000 });
  assert.equal(await evaluate(() => document.querySelector('.clip-studio [role=alert]')?.textContent ?? ''), '');
  console.log('M32:', await evaluate(() => [...document.querySelectorAll('.clip-studio [role=status]')].find(n => n.textContent.includes('Corte salvo')).textContent));
  await driver.saveScreenshot('/tmp/tbs-m32-clip-exported.png');
}

try {
  for (let i = 0; i < 100; i++) {
    if (server.exitCode !== null) throw new Error('O Appium encerrou; consulte o log em /tmp/tbs-android/.');
    try { if ((await fetch('http://127.0.0.1:' + port + '/status')).ok) break; } catch { /* iniciando */ }
    await delay(200);
  }
  driver = await remote({ hostname: '127.0.0.1', port, path: '/', logLevel: 'error', connectionRetryCount: 0, connectionRetryTimeout: 300000,
    waitforTimeout: 20000, capabilities: { platformName: 'Android', 'appium:automationName': 'UiAutomator2',
      'appium:udid': serial, 'appium:deviceName': 'Samsung M32', 'appium:adbPort': Number(adbPort),
      'appium:appPackage': packageName, 'appium:appActivity': 'org.thebiblesystem.app.MainActivity', 'appium:noReset': true,
      'appium:forceAppLaunch': true, 'appium:newCommandTimeout': 180, 'appium:autoGrantPermissions': false,
      'appium:adbExecTimeout': 60000, 'appium:androidInstallTimeout': 120000,
      'appium:uiautomator2ServerInstallTimeout': 120000, 'appium:uiautomator2ServerLaunchTimeout': 90000 } });
  // A imagem em movimento mantém a acessibilidade ocupada; não esperar dez segundos por quadro parado.
  await driver.updateSettings({ waitForIdleTimeout: 0 });
  console.log('M32: sessão Appium pronta.');
  console.log("Orientação inicial:", await driver.getOrientation());
  const pid = adb('shell', 'pidof', packageName).split(' ')[0];
  assert.match(pid, /^\d+$/);
  forwardedPort = adb('forward', 'tcp:0', 'localabstract:webview_devtools_remote_' + pid);
  let page;
  await driver.waitUntil(async () => {
    try {
      const pages = await (await fetch('http://127.0.0.1:' + forwardedPort + '/json/list')).json();
      page = pages.find(candidate => candidate.type === 'page' && /tauri\.localhost/.test(candidate.url));
      return !!page;
    } catch { return false; }
  });
  socket = new WebSocket(page.webSocketDebuggerUrl);
  socket.addEventListener('message', event => {
    const message = JSON.parse(event.data), item = pending.get(message.id);
    if (!item) return;
    clearTimeout(item.timeout); pending.delete(message.id);
    if (message.error) item.reject(new Error(JSON.stringify(message.error))); else item.resolve(message.result);
  });
  await new Promise((resolve, reject) => { socket.addEventListener('open', resolve, { once: true }); socket.addEventListener('error', reject, { once: true }); });
  console.log('M32: WebView do aplicativo completo conectado.');

  if (process.env.TBS_ANDROID_TEST_STEP === 'inspect') {
    console.log(JSON.stringify(await evaluate(() => ({title: document.title, text: document.body.innerText.slice(0, 900), errors: [...document.querySelectorAll('[role=alert]')].map(n => n.textContent)}))));
    await driver.saveScreenshot('/tmp/tbs-m32-full-app.png');
  } else {
    await choose('.pane-switcher select', 'pane-bible');
    await driver.waitUntil(() => evaluate(() => !!document.querySelector('.reading h2')), { timeout: 90000 });
    assert.match(await evaluate(() => document.querySelector('.reading').textContent), /Deus/);
    const chapter = await evaluate(() => document.querySelector('.reading h2').textContent);
    await tap(await evaluate(() => document.querySelector('button[aria-label="Aumentar fonte"]').disabled) ? 'button[aria-label="Diminuir fonte"]' : 'button[aria-label="Aumentar fonte"]');
    console.log('M32: Bíblia BLIVRE local carregada, capítulo: ' + chapter);
    await driver.saveScreenshot('/tmp/tbs-m32-bible.png');
    await choose('.pane-switcher select', 'pane-materials');
    await tap('button[aria-label="Opções do painel 2"]');
    await tapText('Baixar mídia', '.pane-menu button');
    await driver.waitUntil(() => evaluate(() => !!document.querySelector('.material-extraction fieldset:not(:disabled)') || !!document.querySelector('.material-extraction [role=alert]')), { timeout: 90000 });
    const extractionError = await evaluate(() => document.querySelector('.material-extraction [role=alert]')?.textContent);
    assert.ok(!extractionError, extractionError);
    console.log('M32: extrator Python local iniciado.');
    await driver.saveScreenshot('/tmp/tbs-m32-download-ready.png');

    if (process.env.TBS_ANDROID_TEST_STEP === 'material') {
      await materialFlow();
    } else {
      await tapText('Escolher pasta…', '.material-extraction button');
      await selectTree();
      await driver.waitUntil(() => evaluate(() => document.querySelector('.material-extraction input[readonly]').value === 'TBS-Teste'));
      console.log('M32: pasta Downloads/TBS-Teste autorizada pelo seletor nativo.');
      if (process.env.TBS_ANDROID_TEST_STEP !== 'picker') {
        await fill('.material-extraction textarea', process.env.TBS_ANDROID_TEST_URL ?? 'https://www.youtube.com/watch?v=BaW_jenozKc');
        await choose('.extraction-columns label:first-child select', 'MP3 128 kbps');
        await choose('.extraction-columns label:last-child select', 'Até 360p');
        await tapText('Consultar links e formatos', '.material-extraction button');
        await driver.waitUntil(() => evaluate(() => !!document.querySelector('.extraction-summary button') || !!document.querySelector('.material-extraction [role=alert]')), { timeout: 180000, interval: 1000 });
        assert.equal(await evaluate(() => document.querySelector('.material-extraction [role=alert]')?.textContent ?? ''), '');
        console.log('M32: formatos reais do YouTube consultados.');
        await tapText('Baixar arquivos', '.material-extraction button');
        await driver.waitUntil(() => evaluate(() => /completo\(s\)|parcial\(is\)|falha\(s\)/.test(document.querySelector('.extraction-status [role=status]').textContent) || !!document.querySelector('.material-extraction [role=alert]')), { timeout: 300000, interval: 1000 });
        assert.equal(await evaluate(() => document.querySelector('.material-extraction [role=alert]')?.textContent ?? ''), '');
        console.log('M32:', await evaluate(() => document.querySelector('.extraction-status [role=status]').textContent));
        if (process.env.TBS_ANDROID_TEST_STEP !== 'download') await materialFlow();
      }
    }
  }
} catch (error) {
  console.error(error);
  if (driver && await driver.getCurrentPackage().catch(() => '') === packageName) {
    console.error(await evaluate(() => [...document.querySelectorAll('[role=alert]')].map(n => n.textContent)).catch(() => []));
    await driver.saveScreenshot('/tmp/tbs-m32-full-app-error.png').catch(() => {});
  }
  process.exitCode = 1;
} finally {
  socket?.close();
  if (driver && /documentsui/.test(await driver.getCurrentPackage().catch(() => ''))) await driver.back().catch(() => {});
  if (driver) await driver.deleteSession().catch(() => {});
  server.kill('SIGTERM');
  log.end();
  if (forwardedPort) adb('forward', '--remove', 'tcp:' + forwardedPort);
}
