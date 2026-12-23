import assert from 'node:assert/strict';
import { spawn, execFileSync } from 'node:child_process';
import { createWriteStream } from 'node:fs';
import { createServer } from 'node:net';
import { setTimeout as delay } from 'node:timers/promises';
import { remote } from 'webdriverio';

const serial = process.env.TBS_ANDROID_SERIAL;
assert.ok(serial, 'Defina TBS_ANDROID_SERIAL com o identificador do aparelho autorizado.');
const packageName = 'org.thebiblesystem.playertest';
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
const log = createWriteStream('/tmp/tbs-android/mobile-player-appium.log');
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
  assert.equal(await driver.getCurrentPackage(), packageName, 'Tocar somente no APK de teste.');
  let box;
  await driver.waitUntil(async () => {
    box = await evaluate(target => {
      const node = document.querySelector(target);
      if (!node || node.disabled) return null;
      const r = node.getBoundingClientRect();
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

try {
  for (let i = 0; i < 100; i++) {
    if (server.exitCode !== null) throw new Error('O Appium encerrou; consulte o log em /tmp/tbs-android/.');
    try { if ((await fetch('http://127.0.0.1:' + port + '/status')).ok) break; } catch { /* iniciando */ }
    await delay(200);
  }
  driver = await remote({ hostname: '127.0.0.1', port, path: '/', logLevel: 'error', connectionRetryCount: 0, connectionRetryTimeout: 300000,
    waitforTimeout: 20000, capabilities: { platformName: 'Android', 'appium:automationName': 'UiAutomator2',
      'appium:udid': serial, 'appium:deviceName': 'Samsung M32', 'appium:adbPort': Number(adbPort),
      'appium:appPackage': packageName, 'appium:appActivity': '.MainActivity', 'appium:noReset': true,
      'appium:forceAppLaunch': true, 'appium:newCommandTimeout': 180, 'appium:autoGrantPermissions': false,
      'appium:adbExecTimeout': 60000, 'appium:androidInstallTimeout': 120000,
      'appium:uiautomator2ServerInstallTimeout': 120000, 'appium:uiautomator2ServerLaunchTimeout': 90000 } });
  // A imagem em movimento mantém a acessibilidade ocupada; não esperar dez segundos por quadro parado.
  await driver.updateSettings({ waitForIdleTimeout: 0 });
  console.log('M32: sessão Appium pronta.');
  const originalOrientation = await driver.getOrientation();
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
  console.log('M32: WebView do APK de teste conectado.');
  await tap('.clip-studio header button');
  await driver.waitUntil(() => evaluate(() => document.querySelector('video')?.readyState >= 2 && document.querySelector('video').textTracks[0]?.cues?.length > 15));
  await evaluate(() => { const video = document.querySelector('video'); video.pause(); video.currentTime = 1.8; });
  await driver.waitUntil(() => evaluate(() => !document.querySelector('video').seeking && document.querySelector('.clip-preview-caption').textContent.includes('permite')));
  console.log('M32: vídeo e legendas locais carregados.');
  await tap('button[aria-label="Reproduzir"]');
  await driver.waitUntil(() => evaluate(() => !document.querySelector('video').paused && document.querySelector('video').currentTime > 2.1));
  await tap('button[aria-label="Pausar"]');
  await driver.waitUntil(() => evaluate(() => document.querySelector('video').paused), { timeout: 3000 });
  await tap('button[aria-label="Só áudio com legenda"]');
  assert.ok(await evaluate(() => getComputedStyle(document.querySelector('video')).visibility === 'hidden' && !!document.querySelector('.clip-player-controls')));
  await tap('button[aria-label="Mostrar vídeo"]');
  await tap('button[aria-label="Mostrar legenda no player"]');
  assert.equal(await evaluate(() => document.querySelector('.clip-preview-caption').hidden), true);
  await tap('button[aria-label="Mostrar legenda no player"]');
  const originalFont = await evaluate(() => Number.parseFloat(getComputedStyle(document.querySelector('.clip-preview-caption')).fontSize));
  await tap('button[aria-label="Tamanho da legenda"]');
  await tap('button[aria-label="Aumentar fonte da legenda"]');
  await tap('button[aria-label="Aumentar fonte da legenda"]');
  assert.ok(await evaluate(base => Number.parseFloat(getComputedStyle(document.querySelector('.clip-preview-caption')).fontSize) > base * 1.19, originalFont));
  await tap('button[aria-label="Tamanho da legenda"]');
  await driver.saveScreenshot('/tmp/tbs-m32-player-portrait.png');
  const pausedTime = await evaluate(() => document.querySelector('video').currentTime);
  await tap('button[aria-label="Tela cheia"]');
  await driver.waitUntil(async () => await driver.getOrientation() === 'LANDSCAPE' && await evaluate(() => !!document.fullscreenElement && innerWidth > innerHeight));
  console.log('M32: tela cheia horizontal confirmada.');
  const before = await evaluate(() => {
    const caption = document.querySelector('.clip-preview-caption'), r = caption.getBoundingClientRect();
    return { x: r.x + r.width / 2, y: r.y + r.height / 2, width: innerWidth, top: caption.style.top };
  });
  const display = await driver.getWindowRect(), factor = display.width / before.width;
  const x = Math.round(before.x * factor), y = Math.round(before.y * factor);
  await driver.performActions([{ type: 'pointer', id: 'caption', parameters: { pointerType: 'touch' }, actions: [
    { type: 'pointerMove', duration: 0, x, y }, { type: 'pointerDown', button: 0 },
    { type: 'pointerMove', duration: 350, x, y: y - 100 }, { type: 'pointerUp', button: 0 },
  ] }]);
  await driver.releaseActions();
  await driver.waitUntil(() => evaluate(top => document.querySelector('.clip-preview-caption').style.top !== top, before.top));
  await driver.saveScreenshot('/tmp/tbs-m32-player-landscape.png');
  await driver.back();
  await driver.waitUntil(async () => await driver.getOrientation() === originalOrientation && await evaluate(() => !document.fullscreenElement));
  assert.ok(await evaluate(time => document.querySelector('video').paused && Math.abs(document.querySelector('video').currentTime - time) < .1, pausedTime));
  console.log('M32: Voltar do Android restaurou a orientação e preservou a posição.');
  await tap('button[aria-label="Reproduzir"]');
  await tap('button[aria-label="Tela cheia"]');
  await driver.waitUntil(() => evaluate(() => !!document.fullscreenElement && !document.querySelector('video').paused && innerWidth > innerHeight));
  await tap('button[aria-label="Sair da tela cheia"]');
  await driver.waitUntil(async () => await driver.getOrientation() === originalOrientation && await evaluate(() => !document.fullscreenElement && !document.querySelector('video').paused));
  await tap('button[aria-label="Pausar"]');
  console.log('M32 real: reprodução, áudio, CC, fonte, arraste por toque e tela cheia horizontal com retorno preservados. Orientação inicial:', originalOrientation);
} catch (error) {
  if (driver && await driver.getCurrentPackage().catch(() => '') === packageName) {
    await driver.saveScreenshot('/tmp/tbs-m32-player-error.png').catch(() => {});
    if (socket?.readyState === WebSocket.OPEN) console.error(await evaluate(() => document.body.innerText.slice(-1200)).catch(() => 'Sem DOM'));
  }
  throw error;
} finally {
  socket?.close();
  for (const item of pending.values()) clearTimeout(item.timeout);
  if (driver) await driver.deleteSession().catch(() => {});
  server.kill(); log.end();
  if (forwardedPort) adb('forward', '--remove', 'tcp:' + forwardedPort);
}
