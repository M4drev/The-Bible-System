import assert from 'node:assert/strict';
import { execFileSync, spawn } from 'node:child_process';
import { createHash } from 'node:crypto';
import { chmodSync, existsSync, mkdirSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join, resolve } from 'node:path';
import { setTimeout as delay } from 'node:timers/promises';
import { remote } from 'webdriverio';

const root = mkdtempSync(join(tmpdir(), 'tbs-sermon-search-'));
const dataHome = join(root, 'xdg-data');
const configHome = join(root, 'xdg-config');
mkdirSync(dataHome, { recursive: true });
mkdirSync(configHome, { recursive: true });

const outputDir = '/tmp/tbs-sermon-search-evidence';
mkdirSync(outputDir, { recursive: true });

// 1. Gravação completa com mídia real + VTT temporizada + manifest.json com SHA-256
const mainRev = join(root, 'downloads', 'youtube-PrdG01Lc15X', 'extractions', '20261229T180000Z');
mkdirSync(join(mainRev, 'video'), { recursive: true });
mkdirSync(join(mainRev, 'transcripts', 'published'), { recursive: true });

execFileSync('ffmpeg', [
  '-loglevel', 'error',
  '-f', 'lavfi', '-i', 'color=c=0x1c1c1c:s=320x180:d=36',
  '-f', 'lavfi', '-i', 'sine=frequency=440:d=36',
  '-c:v', 'libvpx', '-c:a', 'libvorbis',
  join(mainRev, 'video', 'content.webm'),
]);
execFileSync('ffmpeg', [
  '-loglevel', 'error',
  '-f', 'lavfi', '-i', 'color=c=0x1348dc:s=160x90',
  '-frames:v', '1',
  join(mainRev, 'thumbnail.png'),
]);

// s1 (2s..15s) tem > 65 tokens para que o chunk 2 (16s..33s) preserve start_sec = 16.0s sem recuar para 2.0s.
const vttText = [
  'WEBVTT',
  'Kind: captions',
  'Language: pt-BR',
  '',
  '00:00:02.000 --> 00:00:15.000',
  'Na primeira parte de Lucas quinze versículos treze a dezesseis o filho mais novo recolheu tudo o que lhe pertencia, partiu para uma terra muito distante, desperdiçou todos os seus bens vivendo dissolutamente e passou grande fome e miséria espiritual longe da casa paterna.',
  '',
  '00:00:16.000 --> 00:00:33.000',
  'Em Lucas quinze dezessete a vinte lemos que ele caiu em si, reconheceu o próprio pecado sem desculpas e decidiu levantar-se e voltar para a misericórdia do Pai.',
  '',
].join('\n');

const vttRel = 'transcripts/published/content.pt-BR.vtt';
const vttBytes = Buffer.from(vttText, 'utf8');
writeFileSync(join(mainRev, vttRel), vttBytes);
writeFileSync(
  join(mainRev, 'manifest.json'),
  JSON.stringify(
    {
      schema_version: 1,
      created_at: '2026-12-29T18:00:00Z',
      source: {
        id: 'PrdG01Lc15X',
        title: 'O Filho Pródigo e a Graça',
        channel: 'Canal Exposição Bíblica',
        language: 'pt-BR',
      },
      files: [
        { kind: 'video', path: 'video/content.webm' },
        { kind: 'thumbnail', path: 'thumbnail.png' },
        {
          kind: 'transcript',
          representation: 'source',
          track_kind: 'published',
          language: 'pt-BR',
          path: vttRel,
          sha256: createHash('sha256').update(vttBytes).digest('hex'),
        },
      ],
    },
    null,
    2,
  ),
);

// 2. Segunda gravação para exercitar cancelamento real em andamento sem poluir o LanceDB
const slowRev = join(root, 'slow', 'youtube-SlowCancel1', 'extractions', '20261229T181000Z');
mkdirSync(join(slowRev, 'transcripts', 'published'), { recursive: true });
const slowVtt = Buffer.from(
  'WEBVTT\n\n00:00:01.000 --> 00:00:09.000\nTrecho cuja indexação será cancelada em pleno voo.\n',
  'utf8',
);
writeFileSync(join(slowRev, vttRel), slowVtt);
writeFileSync(
  join(slowRev, 'manifest.json'),
  JSON.stringify(
    {
      schema_version: 1,
      created_at: '2026-12-29T18:10:00Z',
      source: {
        id: 'SlowCancel1',
        title: 'Pregação Cancelada em Teste',
        channel: 'Canal Teste',
        language: 'pt-BR',
      },
      files: [
        {
          kind: 'transcript',
          representation: 'source',
          track_kind: 'published',
          language: 'pt-BR',
          path: vttRel,
          sha256: createHash('sha256').update(slowVtt).digest('hex'),
        },
      ],
    },
    null,
    2,
  ),
);

const fakeAgy = resolve('tests/fixtures/fake_agy_rag.py');
chmodSync(fakeAgy, 0o755);
const slowPidFile = join(root, 'slow-agy.pid');
const binary = resolve(process.env.TBS_BINARY ?? 'src-tauri/target/debug/the-bible-system');
const liveAgy = process.env.TBS_RAG_LIVE_AGY === '1';

const port = 4504;
const env = {
  ...process.env,
  XDG_DATA_HOME: dataHome,
  XDG_CONFIG_HOME: configHome,
  GDK_BACKEND: 'x11',
  TBS_RAG_PYTHON: resolve('tools/sermon-rag/.venv/bin/python'),
  TBS_RAG_LOCAL_FILES_ONLY: '1',
  ...(liveAgy ? {} : { TBS_RAG_AGY_BIN: fakeAgy, TBS_FAKE_AGY_PID_FILE: slowPidFile }),
};

const driver = spawn('tauri-driver', ['--port', String(port), '--native-port', String(port + 1)], {
  env,
  stdio: ['ignore', 'ignore', 'inherit'],
});

let browser;

async function waitForText(selector, pattern, timeout = 90_000) {
  await browser.waitUntil(
    async () => {
      const el = await browser.$(selector);
      if (!(await el.isExisting())) return false;
      return pattern.test(await el.getText());
    },
    { timeout, timeoutMsg: `Esperado ${pattern} em ${selector}` },
  );
}

try {
  for (let i = 0; i < 60; i++) {
    try {
      if ((await fetch(`http://127.0.0.1:${port}/status`)).ok) break;
    } catch {
      /* inicializando tauri-driver */
    }
    await delay(100);
  }

  browser = await remote({
    hostname: '127.0.0.1',
    port,
    path: '/',
    logLevel: 'error',
    connectionRetryCount: 0,
    connectionRetryTimeout: 30_000,
    waitforTimeout: 20_000,
    capabilities: { 'tauri:options': { application: binary } },
  });

  // Abrir aba Buscar pregações e confirmar unicidade da sessão
  const openBtn = await browser.$('.workspace-actions').$('button=Buscar pregações');
  await openBtn.waitForClickable();
  await openBtn.click();
  await waitForText('.sermon-search h1', /Buscar em pregações/);
  await openBtn.click();
  assert.equal((await browser.$$('.sermon-search')).length, 1, 'Clicar novamente foca a mesma aba');

  // Aguardar conexão com a bridge Python + LanceDB
  await waitForText('.sermon-status-bar [role=status]', /Índice vazio/);
  assert.equal(
    await browser.$('[data-testid="sermon-query-input"]').isEnabled(),
    false,
    'Busca permanece desabilitada enquanto o índice estiver vazio',
  );

  // Indexar gravação local com EmbeddingGemma 300M (768D CPU offline) + chunking
  const folderInput = await browser.$('.sermon-index-form input[type="text"]');
  await folderInput.setValue(join(root, 'downloads'));
  const indexBtn = await browser.$('.sermon-index-form').$('button=Indexar pasta');
  await indexBtn.click();

  await waitForText('.sermon-status-bar [role=status]', /Indexação concluída: 1 indexada\(s\)/, 120_000);
  await waitForText('.sermon-indexed-list', /O Filho Pródigo e a Graça/);

  const ledgerCounts = await browser.execute(() =>
    [...document.querySelectorAll('.sermon-ledger-cell strong')].map((el) => el.textContent?.trim()),
  );
  assert.equal(ledgerCounts[0], '1', '1 gravação indexada');
  assert.ok(Number(ledgerCounts[1]) >= 1, 'Ao menos 1 chunk 768D persistido no LanceDB');

  // Cancelamento real de indexação em andamento (quando usando fake_agy_rag determinístico)
  if (!liveAgy) {
    await folderInput.setValue(join(root, 'slow'));
    await indexBtn.click();
    const cancelIndexBtn = await browser.$('.sermon-progress-box').$('button=Cancelar indexação');
    await cancelIndexBtn.waitForClickable({ timeout: 15_000 });
    await browser.waitUntil(() => existsSync(slowPidFile), {
      timeout: 10_000,
      timeoutMsg: 'Subprocesso agy lento deveria ter iniciado',
    });
    const slowPid = Number(readFileSync(slowPidFile, 'utf8').trim());
    await cancelIndexBtn.click();
    await waitForText('.sermon-status-bar [role=status]', /cancelada/i, 15_000);

    // Confirma que o processo filho não ficou órfão e que o índice preservou somente a 1ª gravação
    await delay(200);
    let processStillAlive = true;
    try {
      process.kill(slowPid, 0);
    } catch {
      processStillAlive = false;
    }
    assert.equal(processStillAlive, false, 'Subprocesso agy deve encerrar imediatamente ao cancelar');
    const afterCancelCounts = await browser.execute(() =>
      [...document.querySelectorAll('.sermon-ledger-cell strong')].map((el) => el.textContent?.trim()),
    );
    assert.equal(afterCancelCounts[0], '1', 'Cancelamento não grava vídeo parcial no LanceDB');
  }

  // Fechar a aba Buscar pregações (encerrando o subprocesso Python) e reabri-la sobre o v1.lancedb já persistido
  const closeTabBtn = await browser.$('button[aria-label="Fechar aba Buscar pregações"]');
  await closeTabBtn.waitForClickable();
  await closeTabBtn.click();
  await browser.waitUntil(async () => (await browser.$$('.sermon-search')).length === 0, {
    timeout: 10_000,
    timeoutMsg: 'A aba Buscar pregações deve desmontar ao ser fechada',
  });

  await openBtn.waitForClickable();
  await openBtn.click();
  await waitForText('.sermon-status-bar [role=status]', /Índice pronto com 1 gravação\(ões\)/, 30_000);
  assert.equal(
    await browser.$('.sermon-error').isExisting(),
    false,
    'Reabertura da sessão sobre v1.lancedb existente não deve emitir erro de schema',
  );

  // Busca local de trechos (BM25 + vetor 768D + RRF) sem síntese
  const queryInput = await browser.$('[data-testid="sermon-query-input"]');
  await queryInput.waitForEnabled();
  await queryInput.setValue('Lucas 15:17-20 o que significa cair em si?');
  await (await browser.$('.sermon-query-form').$('button=Só buscar trechos')).click();
  await browser.waitUntil(
    async () => (await browser.$$('[data-testid="sermon-hit-card"]')).length >= 1,
    { timeout: 30_000, timeoutMsg: 'Busca híbrida local deve retornar trechos' },
  );
  await waitForText('.sermon-hits-section', /caiu em si/i);

  // Pergunta com síntese verificada e validação determinística de citações contra o LanceDB
  await (await browser.$('.sermon-query-form').$('button=Perguntar com síntese')).click();
  const verifiedSheet = await browser.$('[data-testid="sermon-verified-answer"]');
  await verifiedSheet.waitForDisplayed({ timeout: 90_000 });
  const citationCards = await browser.$$('[data-testid="sermon-citation-card"]');
  assert.ok(citationCards.length >= 1, 'Resposta afirmativa deve exibir citação verificada');
  const firstCitationText = await citationCards[0].getText();
  assert.match(firstCitationText, /O Filho Pródigo e a Graça/);
  assert.match(firstCitationText, /Canal Exposição Bíblica/);
  const spanBadge = (await (await citationCards[0].$('.sermon-timestamp')).getText()).trim();
  const spanMatch = /^00:(\d{2})\s*–\s*00:(\d{2})$/.exec(spanBadge);
  assert.ok(spanMatch, `Carimbo de tempo inesperado na citação: ${spanBadge}`);
  const citedStartSec = Number(spanMatch[1]);
  const citedEndSec = Number(spanMatch[2]);
  if (!liveAgy) {
    assert.equal(citedStartSec, 16);
    assert.equal(citedEndSec, 33);
  } else {
    assert.ok(citedStartSec >= 2 && citedEndSec === 33, `Intervalo live inesperado: ${spanBadge}`);
  }

  await browser.saveScreenshot(join(outputDir, 'sermon-search-answered-dark.png'));

  // Clicar em "Abrir trecho" e validar abertura e posicionamento exato no player (ClipStudio)
  const openExcerptBtn = await citationCards[0].$('button*=Abrir trecho');
  await openExcerptBtn.waitForClickable();
  await openExcerptBtn.click();

  await browser.waitUntil(
    () =>
      browser.execute((expectedStart) => {
        const video = document.querySelector('.clip-studio video');
        return Boolean(
          video &&
            video.readyState >= 2 &&
            !video.seeking &&
            video.currentTime >= expectedStart - 0.5,
        );
      }, citedStartSec),
    {
      timeout: 25_000,
      timeoutMsg: `O player deve abrir a gravação citada posicionada em ~${citedStartSec}s`,
    },
  );

  const playerCheck = await browser.execute(() => {
    const video = document.querySelector('.clip-studio video');
    const marks = [...document.querySelectorAll('.clip-mark input')].map((el) => el.value);
    const activeCue = video?.textTracks?.[0]?.activeCues?.[0]?.text ?? '';
    const captionOverlay = document.querySelector('.clip-preview-caption span')?.textContent ?? '';
    video?.pause();
    return {
      currentTime: video?.currentTime ?? 0,
      marks,
      activeCue,
      captionOverlay,
      banner: document.querySelector('.clip-jump-banner')?.textContent ?? '',
    };
  });

  const pad2 = (n) => String(n).padStart(2, '0');
  const expectedStartMark = `00:${pad2(citedStartSec)}.000`;
  const expectedEndMark = `00:${pad2(citedEndSec)}.000`;

  assert.ok(
    playerCheck.currentTime >= citedStartSec - 0.5 && playerCheck.currentTime <= citedStartSec + 6.0,
    `Tempo do player fora do trecho citado: ${playerCheck.currentTime} (esperado ~${citedStartSec})`,
  );
  assert.deepEqual(playerCheck.marks, [expectedStartMark, expectedEndMark]);
  assert.ok(playerCheck.banner.includes(`${expectedStartMark} – ${expectedEndMark}`));
  await browser.waitUntil(
    () =>
      browser.execute(() =>
        /Lucas quinze/i.test(document.querySelector('.clip-preview-caption span')?.textContent ?? ''),
      ),
    { timeout: 10_000, timeoutMsg: 'Legenda sincronizada do trecho citado deve aparecer no player' },
  );

  await browser.saveScreenshot(join(outputDir, 'sermon-search-opened-clip.png'));

  // Reativar aba Buscar pregações (caso janela estreita tenha focado Materiais) e testar recusa explícita
  await (await browser.$('[role=tab][title="Buscar pregações"]')).click();
  await queryInput.setValue('Qual foi o orçamento em ouro do templo de Salomão?');
  await (await browser.$('.sermon-query-form').$('button=Perguntar com síntese')).click();

  const refusalBox = await browser.$('[data-testid="sermon-refusal-box"]');
  await refusalBox.waitForDisplayed({ timeout: 90_000 });
  assert.match(
    await refusalBox.getText(),
    /Não encontrei informação suficiente no acervo para responder com segurança\./,
  );
  assert.equal(
    (await browser.$$('[data-testid="sermon-citation-card"]')).length,
    0,
    'Recusa explícita jamais exibe citações',
  );

  // Conferir tema claro e ampliação de fonte a 200% sem overflow horizontal
  await (await browser.$('button[aria-label="Usar tema claro"]')).click();
  await browser.waitUntil(() =>
    browser.execute(() => document.documentElement.dataset.theme === 'light'),
  );
  await browser.saveScreenshot(join(outputDir, 'sermon-search-refusal-light.png'));

  await browser.execute(() => {
    document.documentElement.style.fontSize = '200%';
  });
  await delay(150);
  const noOverflow = await browser.execute(
    () => document.documentElement.scrollWidth <= innerWidth + 1,
  );
  assert.ok(noOverflow, 'Sem overflow horizontal com fonte a 200%');
  await browser.execute(() => {
    document.documentElement.style.removeProperty('font-size');
  });

  console.log(
    'Tauri Fedora (Sermon RAG): indexação 768D LanceDB, cancelamento sem órfãos, busca híbrida, síntese com citação verificada, salto exato no player (16.0s..33.0s), recusa explícita, tema claro e zoom 200% aprovados.',
  );
} catch (error) {
  if (browser) {
    console.error(
      await browser
        .execute(() => document.body.innerText.slice(-2200))
        .catch(() => 'Sem DOM'),
    );
    await browser.saveScreenshot(join(outputDir, 'failure.png')).catch(() => {});
  }
  throw error;
} finally {
  if (browser) await browser.deleteSession().catch(() => {});
  driver.kill('SIGTERM');
  await delay(500);
  rmSync(root, { recursive: true, force: true });
}
