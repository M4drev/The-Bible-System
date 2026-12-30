import { execFileSync, spawn } from 'node:child_process';
import { createHash } from 'node:crypto';
import { chmodSync, existsSync, mkdirSync, mkdtempSync, rmSync, writeFileSync } from 'node:fs';
import { homedir, tmpdir } from 'node:os';
import { join, resolve } from 'node:path';
import { setTimeout as delay } from 'node:timers/promises';
import { remote } from 'webdriverio';

const root = mkdtempSync(join(tmpdir(), 'tbs-readme-shots-'));
const dataHome = join(root, 'xdg-data');
const configHome = join(root, 'xdg-config');
mkdirSync(dataHome, { recursive: true });
mkdirSync(configHome, { recursive: true });

const outputDir = resolve('docs/assets/screenshots');
mkdirSync(outputDir, { recursive: true });

// 1. Fixture sintética de gravação local (vídeo estilizado + áudio + VTT + manifesto)
const sermonRev = join(root, 'downloads', 'youtube-PrdG01Lc15X', 'extractions', '20261230T120000Z');
mkdirSync(join(sermonRev, 'video'), { recursive: true });
mkdirSync(join(sermonRev, 'transcripts', 'published'), { recursive: true });

execFileSync('ffmpeg', [
  '-loglevel', 'error',
  '-f', 'lavfi',
  '-i', 'color=c=0x132033:s=640x360:d=36,drawbox=x=24:y=24:w=592:h=312:color=0x2a4568@0.55:t=2,drawbox=x=48:y=148:w=544:h=2:color=0x4c7ab8@0.45:t=fill',
  '-f', 'lavfi', '-i', 'sine=frequency=330:d=36',
  '-c:v', 'libvpx', '-c:a', 'libvorbis',
  join(sermonRev, 'video', 'content.webm'),
]);
execFileSync('ffmpeg', [
  '-loglevel', 'error',
  '-f', 'lavfi', '-i', 'color=c=0x1d4ed8:s=320x180',
  '-frames:v', '1',
  join(sermonRev, 'thumbnail.png'),
]);

const vttRel = 'transcripts/published/content.pt-BR.vtt';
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
const vttBytes = Buffer.from(vttText, 'utf8');
writeFileSync(join(sermonRev, vttRel), vttBytes);
writeFileSync(
  join(sermonRev, 'manifest.json'),
  JSON.stringify(
    {
      schema_version: 1,
      created_at: '2026-12-30T12:00:00Z',
      source: {
        id: 'PrdG01Lc15X',
        title: 'O Filho Pródigo e a Graça do Pai',
        channel: 'Exposição Bíblica Local',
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

// 2. Wrapper sintético de Baixar mídia com playlist didática em pt-BR (offline)
const extractionServicePy = join(root, 'readme_extraction_service.py');
writeFileSync(
  extractionServicePy,
  [
    'from dataclasses import asdict',
    'from pathlib import Path',
    'import sys',
    'sys.path.insert(0, str(Path.cwd()))',
    'from material_extraction import bridge',
    'from material_extraction.service import MaterialService',
    'from material_extraction.worker import tracks_from',
    '',
    'TITLES = {',
    '    "PrdG01Lc15X": ("O Filho Pródigo e a Graça do Pai (Lucas 15)", 2580, 48_234_496),',
    '    "SmrB10Lc10Y": ("O Bom Samaritano e a Misericórdia (Lucas 10)", 2310, 43_118_080),',
    '    "SmdM13Mt13Z": ("A Parábola do Semeador (Mateus 13)", 2740, 51_380_224),',
    '}',
    '',
    'class ReadmeFixtureService(MaterialService):',
    '    def __init__(self, runner, emit):',
    '        class FixtureRunner:',
    '            check = runner.check',
    '            def request(self, request):',
    '                self.check()',
    '                return {"ok": True}',
    '        super().__init__(FixtureRunner(), emit)',
    '',
    '    def playlist(self, source):',
    '        return {',
    '            "title": "Série Parábolas de Jesus — Estudos Bíblicos",',
    '            "entries": [',
    '                {"id": "PrdG01Lc15X", "title": TITLES["PrdG01Lc15X"][0], "index": 1},',
    '                {"id": "SmrB10Lc10Y", "title": TITLES["SmrB10Lc10Y"][0], "index": 2},',
    '                {"id": "SmdM13Mt13Z", "title": TITLES["SmdM13Mt13Z"][0], "index": 3},',
    '            ],',
    '        }',
    '',
    '    def prepare(self, sources, options):',
    '        variants = [{"ext": "vtt", "url": "https://example.test/?lang=pt"}]',
    '        prepared = []',
    '        for s in sources:',
    '            title, duration, size = TITLES.get(s.id, ("Estudo Bíblico", 1800, 34_000_000))',
    '            info = {',
    '                "id": s.id,',
    '                "title": title,',
    '                "duration": duration,',
    '                "language": "pt-BR",',
    '                "subtitles": {"pt-BR": variants},',
    '                "automatic_captions": {"pt-orig": variants},',
    '            }',
    '            prepared.append({',
    '                "info": info,',
    '                "options": asdict(options),',
    '                "media": {',
    '                    "audio": {"format_id": "251", "size": size // 4, "approximate": False},',
    '                    "video": {"format_id": "136+251", "size": size, "approximate": True},',
    '                },',
    '                "tracks": tracks_from(info),',
    '            })',
    '        return prepared, []',
    '',
    'bridge.MaterialService = ReadmeFixtureService',
    'bridge.main()',
  ].join('\n'),
);
const extractionWrapper = join(root, 'fixture-extraction-python');
writeFileSync(
  extractionWrapper,
  [
    '#!/usr/bin/python3',
    'import os, runpy, sys',
    'if "material_extraction.bridge" in sys.argv:',
    `    runpy.run_path(${JSON.stringify(extractionServicePy)}, run_name="__main__")`,
    'else:',
    '    os.execv("/usr/bin/python3", ["/usr/bin/python3", *sys.argv[1:]])',
  ].join('\n'),
  { mode: 0o755 },
);

const fakeAgy = resolve('tests/fixtures/fake_agy_rag.py');
chmodSync(fakeAgy, 0o755);

const binary = resolve(process.env.TBS_BINARY ?? 'src-tauri/target/debug/the-bible-system');
if (!existsSync(binary)) {
  throw new Error(
    `Executável Tauri não encontrado em ${binary}. Compile antes com: npm run desktop:build -- --debug --no-bundle -- --locked -j 2`,
  );
}

const cargoDriver = join(homedir(), '.cargo', 'bin', 'tauri-driver');
const driverBin = existsSync(cargoDriver) ? cargoDriver : 'tauri-driver';
const port = Number(process.env.TBS_SCREENSHOT_PORT ?? 4524);

const env = {
  ...process.env,
  XDG_DATA_HOME: dataHome,
  XDG_CONFIG_HOME: configHome,
  GDK_BACKEND: 'x11',
  WEBKIT_DISABLE_COMPOSITING_MODE: '1',
  TBS_EXTRACTION_PYTHON: extractionWrapper,
  TBS_RAG_PYTHON: resolve('tools/sermon-rag/.venv/bin/python'),
  TBS_RAG_LOCAL_FILES_ONLY: '1',
  TBS_RAG_AGY_BIN: fakeAgy,
};

const driver = spawn(driverBin, ['--port', String(port), '--native-port', String(port + 1)], {
  env,
  detached: true,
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
      /* aguardando tauri-driver */
    }
    await delay(100);
  }

  browser = await remote({
    hostname: '127.0.0.1',
    port,
    path: '/',
    logLevel: 'error',
    connectionRetryCount: 0,
    connectionRetryTimeout: 60_000,
    waitforTimeout: 20_000,
    capabilities: { 'tauri:options': { application: binary } },
  });

  await browser.setWindowRect(null, null, 1360, 880);
  await waitForText('.offline-status', /Disponível offline/);

  // Abrir Lucas 15 no leitor BLIVRE (Painel 1) e rolar até os versículos 17–20
  const bookSelect = await browser.$('.bible-panel').$('label=Livro').$('select');
  await bookSelect.waitForEnabled();
  await bookSelect.selectByAttribute('value', 'LUK');
  const chapterSelect = await browser.$('.bible-panel').$('label=Capítulo').$('select');
  await chapterSelect.waitForEnabled();
  await chapterSelect.selectByAttribute('value', '15');
  await waitForText('.bible-panel h2', /Lucas 15/);
  await delay(250);
  await browser.execute(() => {
    const sup = [...document.querySelectorAll('.bible-panel .reading-text sup.verse-number')].find(
      (el) => el.textContent?.trim() === '17',
    );
    const scroller = document.querySelector('.bible-panel .reading');
    if (sup && scroller) {
      const supRect = sup.getBoundingClientRect();
      const scrollerRect = scroller.getBoundingClientRect();
      scroller.scrollTop += supRect.top - scrollerRect.top - 16;
    }
  });

  // Painel 2: abrir Buscar pregações, indexar fixture com EmbeddingGemma 300M + LanceDB e perguntar
  const openRagBtn = await browser.$('.workspace-actions').$('button=Buscar pregações');
  await openRagBtn.waitForClickable();
  await openRagBtn.click();
  await waitForText('.sermon-status-bar [role=status]', /Índice vazio/);

  const folderInput = await browser.$('.sermon-index-form input[type="text"]');
  await folderInput.setValue(join(root, 'downloads'));
  await (await browser.$('.sermon-index-form').$('button=Indexar pasta')).click();
  await waitForText('.sermon-status-bar [role=status]', /Indexação concluída: 1 indexada\(s\)/, 120_000);

  // Recolher a gaveta de indexação para destacar a busca e a resposta verificada
  const toggleIndexDrawer = await browser.$('.sermon-header button');
  if (await toggleIndexDrawer.isExisting()) {
    await toggleIndexDrawer.click();
  }

  const queryInput = await browser.$('[data-testid="sermon-query-input"]');
  await queryInput.waitForEnabled();
  await queryInput.setValue('Lucas 15:17-20 o que significa cair em si?');
  await (await browser.$('.sermon-query-form').$('button=Perguntar com síntese')).click();
  await (await browser.$('[data-testid="sermon-verified-answer"]')).waitForDisplayed({ timeout: 90_000 });

  // Posicionar o painel do RAG para mostrar pergunta + síntese + cartão de citação completo
  await browser.execute(() => {
    const answer = document.querySelector('[data-testid="sermon-verified-answer"]');
    const queryForm = document.querySelector('.sermon-query-form');
    if (queryForm) queryForm.scrollIntoView({ block: 'start' });
    else if (answer) answer.scrollIntoView({ block: 'nearest' });
  });
  await delay(250);
  const shot1 = join(outputDir, '01-workspace-rag.png');
  await browser.saveScreenshot(shot1);
  console.log(`Capturado: ${shot1}`);

  // 2. Clicar em "Abrir trecho" para abrir o player posicionado em 00:16.000 – 00:33.000 com legenda e corte 9:16
  const citationCard = (await browser.$$('[data-testid="sermon-citation-card"]'))[0];
  const openExcerptBtn = await citationCard.$('button*=Abrir trecho');
  await browser.execute((el) => el.click(), openExcerptBtn);

  await browser.waitUntil(
    () =>
      browser.execute(() => {
        const video = document.querySelector('.clip-studio video');
        return Boolean(video && video.readyState >= 2 && !video.seeking && video.currentTime >= 15.5);
      }),
    { timeout: 25_000, timeoutMsg: 'Player deve abrir a gravação citada posicionada em ~16s' },
  );
  await browser.execute(() => {
    const video = document.querySelector('.clip-studio video');
    if (video) {
      video.pause();
      video.currentTime = 18;
    }
  });
  await browser.waitUntil(
    () =>
      browser.execute(() => {
        const video = document.querySelector('.clip-studio video');
        const caption = document.querySelector('.clip-preview-caption span')?.textContent ?? '';
        return Boolean(video && !video.seeking && /Lucas quinze/i.test(caption));
      }),
    { timeout: 15_000, timeoutMsg: 'Legenda sincronizada do trecho citado deve aparecer no player' },
  );
  const anchorInput = await browser.$('.clip-editor textarea');
  if (await anchorInput.isExisting()) {
    await anchorInput.setValue('Cair em si · Lucas 15:17-20');
  }
  await delay(250);
  const shot2 = join(outputDir, '02-player-cortes.png');
  await browser.saveScreenshot(shot2);
  console.log(`Capturado: ${shot2}`);

  // 3. Abrir Baixar mídia expandido para mostrar seleção de playlist e estimativa offline
  const openExtractionBtn = await browser.$('.workspace-actions').$('button=Baixar mídia');
  await browser.execute((el) => el.click(), openExtractionBtn);
  await waitForText('.material-extraction [role=status]', /Cole os links e consulte os formatos/);

  const expandPane2 = await browser.$('button[aria-label="Expandir painel 2"]');
  if (await expandPane2.isExisting()) {
    await browser.execute((el) => el.click(), expandPane2);
  }

  const destLabelId = await browser.$('.material-extraction').$('label=Pasta de destino').getAttribute('for');
  await (await browser.$(`[id="${destLabelId}"]`)).setValue('/home/usuario/Videos/Pregacoes');
  const linksBox = await browser.$('.material-extraction textarea');
  await linksBox.setValue('https://youtube.com/playlist?list=PLParabolasEstudoBiblico');
  await browser.execute(
    (el) => el.click(),
    await browser.$('.material-extraction').$('button=Consultar links e formatos'),
  );
  await waitForText('.extraction-selection', /3 de 3 vídeos selecionados/);
  await browser.execute(
    (el) => el.click(),
    await browser.$('.extraction-selection').$('button=Continuar com seleção'),
  );
  await waitForText('.extraction-summary', /Espaço livre no destino/);
  await browser.execute(() => {
    document.querySelector('.extraction-summary')?.scrollIntoView({ block: 'end' });
  });
  await delay(250);
  const shot3 = join(outputDir, '03-baixar-midia.png');
  await browser.saveScreenshot(shot3);
  console.log(`Capturado: ${shot3}`);

  // 4. Restaurar painéis divididos, ativar Tema Claro e mostrar Leitura + Busca Bíblica Offline lado a lado
  await browser.execute(() => {
    document
      .querySelector('.workspace-pane:not([hidden]) button[aria-label="Restaurar divisões"]')
      ?.click();
  });
  await browser.execute((el) => el.click(), await browser.$('button[aria-label="Usar tema claro"]'));
  await browser.waitUntil(() =>
    browser.execute(() => document.documentElement.dataset.theme === 'light'),
  );

  // Garantir foco no Painel 2, abrir uma segunda aba da Bíblia nele e buscar "misericórdia"
  const paneSwitcher = await browser.$('.pane-switcher select');
  if (await paneSwitcher.isExisting()) {
    const options = await paneSwitcher.$$('option');
    if (options.length >= 2) {
      const secondVal = await options[1].getAttribute('value');
      await paneSwitcher.selectByAttribute('value', secondVal);
    }
  }
  await browser.execute((el) => el.click(), await browser.$('.workspace-actions').$('button=＋ Bíblia'));
  await browser.waitUntil(async () => (await browser.$$('.bible-panel')).length >= 2);
  const secondSearchInput = (await browser.$$('.bible-panel input[id$="reader-search-query"]'))[1];
  await secondSearchInput.waitForEnabled();
  await secondSearchInput.setValue('misericórdia');
  const secondSearchBtn = (await browser.$$('.bible-panel button[type="submit"]'))[1];
  await browser.execute((el) => el.click(), secondSearchBtn);
  await browser.waitUntil(
    async () => (await browser.$$('.bible-panel .reader-search-results li')).length >= 3,
    { timeout: 15_000, timeoutMsg: 'Busca bíblica offline deve listar resultados' },
  );
  await delay(250);
  const shot4 = join(outputDir, '04-biblia-offline-claro.png');
  await browser.saveScreenshot(shot4);
  console.log(`Capturado: ${shot4}`);
} finally {
  if (browser) await browser.deleteSession().catch(() => {});
  try {
    if (driver.pid) process.kill(-driver.pid, 'SIGTERM');
  } catch {
    driver.kill('SIGTERM');
  }
  await delay(500);
  rmSync(root, { recursive: true, force: true });
}
