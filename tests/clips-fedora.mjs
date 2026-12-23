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
  await browser.waitUntil(() => browser.execute(() => document.querySelector('.clip-studio video').readyState >= 2));
  await browser.execute(() => {
    const video = document.querySelector('.clip-studio video');
    video.pause(); video.currentTime = 10;
    document.querySelector('.clip-media-shell').focus();
  });
  await browser.waitUntil(() => browser.execute(() => !document.querySelector('.clip-studio video').seeking));
  await browser.keys('ArrowLeft');
  await browser.waitUntil(() => browser.execute(() => Math.abs(document.querySelector('.clip-studio video').currentTime - 5) < .1));
  await browser.execute(() => {
    window.testForwardScales = [];
    document.querySelector('[aria-label="Avançar 5 segundos"]').addEventListener('animationstart', event => {
      const icon = event.target;
      setTimeout(() => window.testForwardScales.push(new DOMMatrixReadOnly(getComputedStyle(icon).transform).a), 80);
    });
  });
  await browser.keys('ArrowRight');
  await browser.waitUntil(() => browser.execute(() => Math.abs(document.querySelector('.clip-studio video').currentTime - 10) < .1));
  await browser.waitUntil(() => browser.execute(() => window.testForwardScales[0] < .99));
  await browser.waitUntil(() => browser.execute(() => getComputedStyle(document.querySelector('[aria-label="Avançar 5 segundos"] svg')).transform === 'none'));
  await browser.$('[aria-label="Avançar 5 segundos"]').click();
  await browser.waitUntil(() => browser.execute(() => Math.abs(document.querySelector('.clip-studio video').currentTime - 15) < .1 && window.testForwardScales[1] < .99));
  await browser.waitUntil(() => browser.execute(() => getComputedStyle(document.querySelector('[aria-label="Avançar 5 segundos"] svg')).transform === 'none'));
  await browser.execute(() => document.querySelector('.clip-media-shell').focus());
  await browser.keys('ArrowDown');
  await browser.waitUntil(() => browser.execute(() => Math.abs(Number(document.querySelector('.clip-volume input').value) - .95) < .001));
  await browser.keys('ArrowUp');
  await browser.keys(' ');
  await browser.waitUntil(() => browser.execute(() => !document.querySelector('.clip-studio video').paused && document.querySelector('.clip-studio video').volume > .95));
  await browser.waitUntil(() => browser.$('[aria-label="Pausar"]').isExisting());
  await browser.keys(' ');
  await browser.waitUntil(() => browser.execute(() => document.querySelector('.clip-studio video').paused));
  // O controle deve refletir o estado nativo depois de cada clique e atalho.
  for (let i = 0; i < 2; i++) {
    await browser.$('[aria-label="Reproduzir"]').click();
    await browser.waitUntil(() => browser.execute(() => {
      const button = document.querySelector('[aria-label="Pausar"]');
      return !document.querySelector('.clip-studio video').paused && button?.querySelector('path')?.getAttribute('d') === 'M8 5v14M16 5v14';
    }));
    await browser.$('[aria-label="Pausar"]').click();
    await browser.waitUntil(() => browser.execute(() => {
      const button = document.querySelector('[aria-label="Reproduzir"]');
      return document.querySelector('.clip-studio video').paused && button?.querySelector('path')?.getAttribute('d') === 'M8 5 19 12 8 19Z';
    }));
  }
  // Clicar no meio da trilha deve colocar a bolinha e o valor no mesmo ponto.
  for (const selector of ['.clip-volume input', '.clip-timeline']) {
    const range = await browser.$(selector);
    const box = await range.getLocation(), size = await range.getSize();
    await browser.performActions([{ type: 'pointer', id: 'range', parameters: { pointerType: 'mouse' }, actions: [
      { type: 'pointerMove', duration: 0, x: Math.round(box.x + size.width / 2), y: Math.round(box.y + size.height / 2) },
      { type: 'pointerDown', button: 0 }, { type: 'pointerUp', button: 0 },
    ] }]);
    await browser.releaseActions();
    await browser.waitUntil(() => browser.execute(target => {
      const input = document.querySelector(target);
      const ratio = (Number(input.value) - Number(input.min)) / (Number(input.max) - Number(input.min));
      return Math.abs(ratio - .5) < .03 && getComputedStyle(input).padding === '0px';
    }, selector));
  }
  await browser.$('.clip-player-controls').saveScreenshot('/tmp/tbs-player-ranges.png');
  await clickEditorButton('Recolher edição');
  // A altura limitada não deve encolher a largura nem deslocar o quadro à esquerda.
  await browser.execute(() => { document.querySelector('.clip-media-shell').style.width = '1300px'; });
  await browser.waitUntil(() => browser.execute(() => {
    const shell = document.querySelector('.clip-media-shell'), stage = document.querySelector('.clip-stage');
    return Math.abs(stage.getBoundingClientRect().width - shell.clientWidth) < 1;
  }));
  assert.ok(await browser.execute(() => {
    const stage = document.querySelector('.clip-stage').getBoundingClientRect();
    const plane = document.querySelector('.clip-caption-plane').getBoundingClientRect();
    return stage.width > 1200 && plane.width < stage.width - 100 &&
      Math.abs(plane.left + plane.width / 2 - stage.left - stage.width / 2) < 1 &&
      Math.abs(plane.top + plane.height / 2 - stage.top - stage.height / 2) < 1;
  }), 'Imagem e legenda centralizadas quando a altura limita o vídeo');
  await browser.execute(() => {
    document.querySelector('[aria-label="Só áudio com legenda"]').click();
  });
  await browser.waitUntil(() => browser.execute(() => !!document.querySelector('.audio-only') && !!document.querySelector('.clip-player-controls')));
  assert.ok(await browser.execute(() => {
    const stage = document.querySelector('.clip-stage').getBoundingClientRect();
    const plane = document.querySelector('.clip-caption-plane').getBoundingClientRect();
    return Math.abs(stage.width - document.querySelector('.clip-media-shell').clientWidth) < 1 &&
      Math.abs(plane.width - stage.width) < 1 && Math.abs(plane.left - stage.left) < 1 &&
      getComputedStyle(document.querySelector('.clip-stage video')).visibility === 'hidden';
  }), 'A superfície de áudio preenche toda a largura');
  await browser.execute(() => { document.querySelector('.clip-media-shell').style.removeProperty('width'); });
  await clickEditorButton('Editar corte');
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
    document.querySelector('[aria-label="Mostrar vídeo"]').click();
  });
  const normalFont = Number.parseFloat((await browser.$('.clip-preview-caption').getCSSProperty('font-size')).value);
  await browser.$('button[aria-label="Tamanho da legenda"]').click();
  assert.ok(await browser.execute(() => {
    const panel = document.querySelector('.clip-caption-settings').getBoundingClientRect();
    const controls = document.querySelector('.clip-player-controls').getBoundingClientRect();
    return panel.left >= controls.left && panel.right <= controls.right;
  }), 'Configuração de fonte cabe na largura do player');
  await browser.saveScreenshot('/tmp/tbs-caption-font-settings.png');
  await browser.$('[aria-label="Aumentar fonte da legenda"]').click();
  await browser.waitUntil(() => browser.execute(() => document.querySelector('.clip-caption-settings output')?.textContent === '110%'));
  const largerFont = Number.parseFloat((await browser.$('.clip-preview-caption').getCSSProperty('font-size')).value);
  assert.ok(largerFont > normalFont * 1.09, 'A fonte aumenta enquanto a legenda mantém o mesmo texto');
  await browser.$('[aria-label="Diminuir fonte da legenda"]').click();
  assert.equal(await browser.$('.clip-caption-settings output').getText(), '100%');
  await browser.$('[aria-label="Aumentar fonte da legenda"]').click();
  await browser.$('button=Restaurar 100%').click();
  assert.equal(await browser.$('.clip-caption-settings output').getText(), '100%');
  await browser.$('button[aria-label="Tamanho da legenda"]').click();
  assert.equal(await browser.execute(() => document.querySelector('.clip-studio video').controls), false);
  await browser.$('[aria-label="Mostrar legenda no player"]').click();
  assert.equal(await browser.execute(() => document.querySelector('.clip-preview-caption').hidden), true);
  await browser.$('[aria-label="Mostrar legenda no player"]').click();
  await browser.$('[aria-label="Tela cheia"]').click();
  await browser.waitUntil(() => browser.execute(() => document.fullscreenElement?.classList.contains('clip-media-shell')));
  await browser.waitUntil(() => browser.execute(() => {
    const stage = document.querySelector('.clip-stage').getBoundingClientRect();
    const plane = document.querySelector('.clip-caption-plane').getBoundingClientRect();
    return plane.width <= stage.width + 1 && plane.height <= stage.height + 1 && plane.width > stage.width * .7 &&
      Math.abs(plane.left + plane.width / 2 - stage.left - stage.width / 2) < 1 &&
      Math.abs(plane.top + plane.height / 2 - stage.top - stage.height / 2) < 1;
  }));
  await browser.saveScreenshot('/tmp/tbs-player-fullscreen.png');
  await browser.$('button[aria-label="Tamanho da legenda"]').click();
  await browser.$('[aria-label="Aumentar fonte da legenda"]').click();
  assert.equal(await browser.$('.clip-caption-settings output').getText(), '110%');
  await browser.$('button=Restaurar 100%').click();
  await browser.$('button[aria-label="Tamanho da legenda"]').click();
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
  await browser.$('[aria-label="Sair da tela cheia"]').click();
  await browser.waitUntil(() => browser.execute(() => !document.fullscreenElement));
  await browser.waitUntil(() => browser.execute(() => {
    const stage = document.querySelector('.clip-stage').getBoundingClientRect();
    const plane = document.querySelector('.clip-caption-plane').getBoundingClientRect();
    return plane.width <= stage.width + 1 && plane.height <= stage.height + 1;
  }));
  await browser.saveScreenshot('/tmp/tbs-player-controls.png');
  await clickEditorButton('Marcar início aqui');
  assert.equal(await browser.$('.clip-mark:first-of-type input').getValue(), '00:00.750');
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
  await browser.$('button[aria-label="Tamanho da legenda"]').click();
  await browser.$('[aria-label="Aumentar fonte da legenda"]').click();
  await browser.$('button[aria-label="Tamanho da legenda"]').click();
  await clickEditorButton('Prévia do corte');
  await browser.waitUntil(() => browser.execute(() => {
    const frame = document.querySelector('.clip-preview-frame');
    return frame?.querySelector('.clip-preview-caption')?.textContent === 'Primeira' &&
      Math.abs(frame.clientWidth / frame.clientHeight - 9 / 16) < .02 &&
      frame.querySelector('video').clientHeight < frame.clientHeight / 2;
  }));
  await browser.waitUntil(() => browser.execute(() => document.querySelector('.clip-preview-background')?.naturalWidth === 720));
  assert.ok(await browser.execute(() => {
    const frame = document.querySelector('.clip-preview-frame');
    const font = Number.parseFloat(getComputedStyle(frame.querySelector('.clip-preview-caption')).fontSize);
    return Math.abs(font - 26 * 1.1 * frame.clientWidth / 720) < .02;
  }), 'A prévia usa o tamanho de fonte escolhido no player');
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
    return !video.controls && video.paused && !video.seeking && Math.abs(video.currentTime - 2.25) < .08;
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
    return !!document.querySelector('.clip-player-controls') && player?.readyState >= 2 && player.textTracks[0]?.cues?.[0]?.text === 'Somente áudio.';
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
