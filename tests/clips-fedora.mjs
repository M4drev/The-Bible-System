import assert from 'node:assert/strict';
import { spawn, execFileSync } from 'node:child_process';
import { mkdirSync, mkdtempSync, rmSync, writeFileSync } from 'node:fs';
import { join, resolve } from 'node:path';
import { tmpdir } from 'node:os';
import { setTimeout as delay } from 'node:timers/promises';
import { remote } from 'webdriverio';

const root = mkdtempSync(join(tmpdir(), 'tbs-clips-'));
const material = join(root, 'material');
mkdirSync(material);
execFileSync('ffmpeg', ['-loglevel', 'error', '-f', 'lavfi', '-i', 'color=black:s=320x180:d=30', '-f', 'lavfi', '-i', 'sine=d=30', '-c:v', 'libvpx', '-c:a', 'libvorbis', join(material, 'video.webm')]);
writeFileSync(join(material, 'legenda.vtt'), 'WEBVTT\n\n00:00.000 --> 00:06.000\nPrimeira<00:01.500><c> linha.</c>\n\n00:06.000 --> 00:30.000\nSegunda linha.\n');
execFileSync('ffmpeg', ['-loglevel', 'error', '-f', 'lavfi', '-i', 'color=red:s=160x90',
  '-frames:v', '1', join(material, 'thumbnail.png')]);
writeFileSync(join(material, 'manifest.json'), JSON.stringify({
  source: { title: 'O chamado · vídeo original' },
  files: [{ kind: 'thumbnail', path: 'thumbnail.png' }],
}));
const binary = resolve(process.env.TBS_BINARY ?? 'src-tauri/target/debug/the-bible-system');
const audioOnly = join(root, 'audio');
mkdirSync(audioOnly);
execFileSync('ffmpeg', ['-loglevel', 'error', '-f', 'lavfi', '-i', 'sine=d=6', join(audioOnly, 'faixa.wav')]);
writeFileSync(join(audioOnly, 'legenda.vtt'), 'WEBVTT\n\n00:00.000 --> 00:06.000\nSomente áudio.\n');
const config = join(root, 'config');
mkdirSync(join(config, 'gtk-3.0'), { recursive: true });
writeFileSync(join(config, 'gtk-3.0', 'bookmarks'), 'file://' + material + ' Material de teste\nfile://' + audioOnly + ' Áudio de teste\n');
const env = { ...process.env, XDG_CONFIG_HOME: config, XDG_DATA_HOME: root, TBS_BINARY: binary, GDK_BACKEND: 'x11' };
const driver = spawn('tauri-driver', ['--port', '4494', '--native-port', '4495'], { env, stdio: 'inherit' });
let browser;
async function clickEditorButton(label) {
  const clicked = await browser.execute(text => {
    const button = [...document.querySelectorAll('.clip-studio button')]
      .find(candidate => candidate.textContent === text);
    if (!button || button.disabled) return false;
    button.click();
    return true;
  }, label);
  assert.ok(clicked, label);
}

try {
  for (let i = 0; i < 60; i++) { try { if ((await fetch('http://127.0.0.1:4494/status')).ok) break; } catch { /* inicializando */ } await delay(100); }
  browser = await remote({ hostname: '127.0.0.1', port: 4494, path: '/', logLevel: 'error', connectionRetryCount: 0, waitforTimeout: 10000, capabilities: { 'tauri:options': { application: binary } } });
  await browser.$('button=Abrir pasta…').click();
  execFileSync('python3', ['tests/fixtures/choose_clip_folder.py', 'Material de teste'], { env, stdio: 'inherit' });
  await browser.waitUntil(() => browser.execute(() => document.querySelector('.clip-studio video')?.textTracks[0]?.cues?.length === 3));
  assert.equal(await browser.$('.clip-credits strong').getText(), 'O chamado · vídeo original');
  const layout = await browser.execute(() => {
    const screen = document.querySelector('.clip-screen').getBoundingClientRect();
    const editor = document.querySelector('.clip-editor').getBoundingClientRect();
    return { width: innerWidth, screenRight: screen.right, editorLeft: editor.left, screenBottom: screen.bottom, editorTop: editor.top };
  });
  if (layout.width >= 1000) assert.ok(layout.editorLeft >= layout.screenRight, 'Edição lateral');
  if (layout.width <= 400) assert.ok(layout.editorTop >= layout.screenBottom, 'Edição abaixo do player');
  await browser.execute(() => {
    const video = document.querySelector('.clip-studio video');
    video.pause(); video.currentTime = 10; video.volume = .5;
    document.querySelector('.clip-screen').focus();
  });
  await browser.waitUntil(() => browser.execute(() => !document.querySelector('.clip-studio video').seeking));
  await browser.keys('ArrowLeft');
  await browser.waitUntil(() => browser.execute(() => Math.abs(document.querySelector('.clip-studio video').currentTime - 5) < .1));
  await browser.keys('ArrowRight');
  await browser.waitUntil(() => browser.execute(() => Math.abs(document.querySelector('.clip-studio video').currentTime - 10) < .1));
  await browser.keys('ArrowDown');
  assert.ok(await browser.execute(() => Math.abs(document.querySelector('.clip-studio video').volume - .45) < .01));
  await browser.keys('ArrowUp');
  await browser.keys(' ');
  await browser.waitUntil(() => browser.execute(() => !document.querySelector('.clip-studio video').paused));
  await browser.keys(' ');
  await browser.waitUntil(() => browser.execute(() => document.querySelector('.clip-studio video').paused));
  await browser.execute(() => {
    const select = document.querySelector('.clip-screen select');
    select.value = 'audio'; select.dispatchEvent(new Event('change', { bubbles: true }));
  });
  await browser.waitUntil(() => browser.execute(() => !!document.querySelector('.audio-only') && !!document.querySelector('.clip-audio-controls')));
  for (const [time, expected] of [[.75, 'Primeira'], [1.75, 'Primeira linha.'], [.75, 'Primeira']]) {
    await browser.execute(position => {
      const video = document.querySelector('.clip-studio video');
      video.pause();
      video.currentTime = position;
    }, time);
    await browser.waitUntil(() => browser.execute(text => {
      const video = document.querySelector('.clip-studio video');
      return !video.seeking && video.textTracks[0].activeCues[0]?.text === text &&
        document.querySelector('.clip-preview-caption span')?.textContent === text;
    }, expected));
  }
  await browser.execute(() => {
    const select = document.querySelector('.clip-screen select');
    select.value = 'video'; select.dispatchEvent(new Event('change', { bubbles: true }));
  });
  const caption = await browser.$('.clip-preview-caption');
  const oldTop = await caption.getCSSProperty('top');
  const location = await caption.getLocation();
  const size = await caption.getSize();
  await browser.performActions([{ type: 'pointer', id: 'caption', parameters: { pointerType: 'mouse' }, actions: [
    { type: 'pointerMove', duration: 0, x: Math.round(location.x + size.width / 2), y: Math.round(location.y + size.height / 2) },
    { type: 'pointerDown', button: 0 },
    { type: 'pointerMove', duration: 250, x: Math.round(location.x + size.width / 2), y: Math.round(location.y + size.height / 2 - 30) },
    { type: 'pointerUp', button: 0 },
  ] }]);
  await browser.releaseActions();
  assert.notEqual((await caption.getCSSProperty('top')).value, oldTop.value);
  await clickEditorButton('Marcar início aqui');
  assert.equal(await browser.$('.clip-mark input').getValue(), '00:00.750');
  await browser.execute(() => {
    const video = document.querySelector('.clip-studio video');
    video.currentTime = 2.25;
    video.playbackRate = .5;
  });
  await browser.waitUntil(() => browser.execute(() => !document.querySelector('.clip-studio video').seeking));
  await clickEditorButton('Marcar fim aqui');
  await browser.$('.clip-composition textarea').setValue('Um chamado inesperado');
  const endingSelects = await browser.$$('section[aria-label="Encerramento"] select');
  assert.equal(endingSelects.length, 2);
  assert.deepEqual(await endingSelects.map(select => select.getValue()), ['random', 'random']);
  await browser.execute(() => {
    const selects = [...document.querySelectorAll('section[aria-label="Encerramento"] select')];
    for (const [index, value] of ['wipe', '0'].entries()) {
      selects[index].value = value;
      selects[index].dispatchEvent(new Event('change', { bubbles: true }));
    }
  });
  await clickEditorButton('Prévia do corte');
  await browser.waitUntil(() => browser.execute(() => {
    const frame = document.querySelector('.clip-preview-frame');
    return frame?.querySelector('.clip-preview-caption')?.textContent === 'Primeira' &&
      Math.abs(frame.clientWidth / frame.clientHeight - 9 / 16) < .02 &&
      frame.querySelector('video').clientHeight < frame.clientHeight / 2;
  }));
  await browser.waitUntil(() => browser.execute(() => document.querySelector('.clip-preview-background')?.naturalWidth === 720));
  assert.ok(await browser.execute(() => {
    const canvas = document.createElement('canvas');
    canvas.width = 720;
    canvas.height = 1280;
    const pixels = canvas.getContext('2d');
    pixels.drawImage(document.querySelector('.clip-preview-background'), 0, 0);
    const thumbnail = pixels.getImageData(110, 1040, 1, 1).data;
    const heading = pixels.getImageData(73, 110, 572, 240).data;
    return thumbnail[0] > 170 && thumbnail[1] < 60 &&
      heading.some((channel, index) => index % 4 === 0 && channel > 190);
  }));
  await browser.waitUntil(() => browser.execute(() => {
    const video = document.querySelector('.clip-preview-frame video');
    return video.paused && !video.seeking && Math.abs(video.currentTime - 2.25) < .08 &&
      document.querySelector('.clip-preview-caption')?.textContent === 'Primeira linha.';
  }));
  await browser.waitUntil(() => browser.execute(() => document.querySelector('.clip-outro.wipe')));
  await browser.waitUntil(() => browser.execute(() => document.querySelector('.clip-preview-actions button').textContent === 'Reproduzir prévia'), { timeout: 10000 });
  await clickEditorButton('Reproduzir prévia');
  await browser.waitUntil(() => browser.execute(() =>
    document.querySelector('.clip-preview-caption')?.textContent === 'Primeira'));
  await clickEditorButton('Voltar à gravação');
  await browser.waitUntil(() => browser.execute(() => {
    const video = document.querySelector('.clip-studio video');
    return video.controls && video.paused && !video.seeking && Math.abs(video.currentTime - 2.25) < .08;
  }));
  await browser.execute(() => {
    window.testPlayer = document.querySelector('.clip-studio video');
    window.testPlayer.currentTime = 3;
  });
  await browser.waitUntil(() => browser.execute(() => !window.testPlayer.seeking));
  await clickEditorButton('Marcar início aqui');
  await browser.execute(() => {
    window.testPlayer.playbackRate = .5;
    void window.testPlayer.play();
  });
  await browser.waitUntil(() => browser.execute(() => !window.testPlayer.paused));
  await clickEditorButton('Recolher edição');
  await clickEditorButton('Editar corte');
  const playback = await browser.execute(() => ({
    samePlayer: document.querySelector('.clip-studio video') === window.testPlayer,
    paused: window.testPlayer.paused,
    time: window.testPlayer.currentTime,
  }));
  assert.ok(playback.samePlayer && !playback.paused, JSON.stringify(playback));
  await browser.execute(() => { window.testPlayer.pause(); window.testPlayer.currentTime = 7; });
  await browser.waitUntil(() => browser.execute(() => !window.testPlayer.seeking));
  await clickEditorButton('Marcar fim aqui');
  await browser.execute(() => { void window.testPlayer.play(); });
  await browser.execute(() => {
    window.testProgress = [];
    window.testProgressObserver = new MutationObserver(() => {
      const progress = document.querySelector('.clip-render-progress progress');
      if (progress) window.testProgress.push(progress.value);
    });
    window.testProgressObserver.observe(document.querySelector('.clip-studio'), {
      subtree: true, childList: true, attributes: true,
    });
  });
  await clickEditorButton('Exportar MP4 com legenda');
  await browser.waitUntil(() => browser.execute(() => document.querySelector('.clip-studio [role=status] strong')?.textContent));
  assert.ok(await browser.execute(() => {
    window.testProgressObserver.disconnect();
    return window.testProgress.some(value => value > 0 && value <= 99);
  }));
  const path = await browser.$('.clip-studio [role=status] strong').getText();
  assert.equal(join(material, 'Cortes'), resolve(path, '..'));
  const info = JSON.parse(execFileSync('ffprobe', ['-v','error','-show_streams','-show_format','-of','json',path], { encoding: 'utf8' }));
  assert.deepEqual(info.streams.map(s => s.codec_name), ['h264', 'aac']);
  assert.equal(info.streams[0].height, 1280);
  assert.ok(+info.format.duration > 6 && +info.format.duration < 11);
  assert.ok(await browser.execute(() => !window.testPlayer.paused && window.testPlayer.currentTime > 7));
  await browser.$('button=Abrir pasta…').click();
  execFileSync('python3', ['tests/fixtures/choose_clip_folder.py', 'Áudio de teste'], { env, stdio: 'inherit' });
  await browser.waitUntil(() => browser.execute(() => {
    const player = document.querySelector('.clip-studio video');
    return player?.readyState >= 2 && player.textTracks[0]?.cues?.[0]?.text === 'Somente áudio.';
  }));
  assert.equal(await browser.$('button=Exportar MP4 com legenda').isExisting(), false);
  console.log('Tauri Fedora: legendas sincronizadas, prévia 9:16, progresso da renderização e MP4 exportado.');
} catch (e) {
  if (browser) console.error(await browser.execute(() => document.body.innerText.slice(-1100)).catch(() => 'Sem DOM'));
  throw e;
} finally {
  if (browser) await browser.deleteSession().catch(() => {});
  driver.kill(); await delay(300); rmSync(root, { recursive: true, force: true });
}
