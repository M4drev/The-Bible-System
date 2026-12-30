# Preparação open source e documentação visual — T24

> Evidência da entrega `T24` (`E13`), concluída em 30/12/2026. Consulte o [plano atual](../../planejamento/plano.md).

## Escopo entregue

- **Licenciamento e metadados:** criado [LICENSE](../../../LICENSE) e [NOTICE](../../../NOTICE) com a licença **MIT** (`Copyright (c) 2026 Matheus`) para o código-fonte e aviso separado de terceiros para a **Bíblia Livre — BLIVRE** (**CC BY 4.0**), pacote histórico **BPM** (Domínio Público), fontes **IBM Plex** (**SIL OFL 1.1**) e bundle de teste **Three.js** (**MIT**). Declarados `"license": "MIT"` e `"repository"` em [package.json](../../../package.json) e `license = "MIT"` / `repository` em [Cargo.toml](../../../src-tauri/Cargo.toml).
- **Limpeza de artefatos e proteção local:** removidos do índice Git e do disco local os 66 pacotes `content/sources/nva/*.zip` não utilizados pelo aplicativo nem pelas suítes de teste (mantendo [nva-snapshots.json](../../../content/sources/nva-snapshots.json) com hashes e revisões). Adicionado `/content/research/` em [.gitignore](../../../.gitignore). Incluído o ajuste de centralização e espaçamento da coluna de leitura em [BibleReader.css](../../../src/features/bible/ui/BibleReader.css).
- **Captura automatizada de telas reais:** implementado [capture-readme-screenshots.mjs](../../../tools/capture-readme-screenshots.mjs) (`npm run docs:screenshots`), que executa o binário Tauri real via `tauri-driver` e `WebKitWebDriver` (`WEBKIT_DISABLE_COMPOSITING_MODE=1`) em `XDG_DATA_HOME` temporário isolado, populando fixtures sintéticas autorais (FFmpeg, VTT sincronizado, `EmbeddingGemma 300M` 768D + LanceDB e extrator sintético) e salvando 4 capturas `1360 × 880` em `docs/assets/screenshots/`.
- **Documentação principal:** reescrito [README.md](../../../README.md) de forma concisa e direta, com badges, motivação offline-first, estado atual da dependência de IA em nuvem (`agy`) vs. execução local, passo a passo visual das 4 áreas do aplicativo, instalação completa, comandos de verificação e roadmap.

## Verificações executadas (Fedora 44 x86_64)

- **Frontend e compilação:** `npm run check` (`tsc --noEmit` e `eslint . --max-warnings 0`) e `npm run build` (`vite build`) aprovados sem avisos.
- **Testes de domínio (Node 24):** `node --test tests/resolve-passage.test.mjs tests/workspace.test.mjs tests/player-time.test.mjs tests/sermon-rag-contracts.test.mjs` — 16 testes aprovados.
- **Preparação bíblica (Python):** `python3 -B -m unittest discover -s tests/preparation` — 5 testes aprovados após a remoção de `content/sources/nva/*.zip`.
- **Núcleo nativo (Rust / Tauri 2):** `cargo fmt --check`, `cargo check --locked`, `cargo clippy --locked --all-targets -- -D warnings`, `cargo test --locked --features tauri/custom-protocol` (17 testes aprovados) e `npm run desktop:build -- --debug --no-bundle -- --locked -j 2`.
- **Aplicativo completo no Fedora (WebKitGTK):**
  - `npm run docs:screenshots` aprovado contra `./src-tauri/target/debug/the-bible-system`, gerando e validando visualmente `01-workspace-rag.png`, `02-player-cortes.png`, `03-baixar-midia.png` e `04-biblia-offline-claro.png`.
  - `bwrap --unshare-net --bind / / --dev-bind /dev /dev --setenv TBS_OFFLINE 1 node tests/reader-fedora.mjs` aprovado sem rede externa, validando leitura, busca, contrastes (`7.03`, `6.76`, `15.48`) e ausência de overflow horizontal em `380 px` com fonte a `200%` após o ajuste em `BibleReader.css`.
- **Integridade documental:** `git diff --check` e conferência automatizada de todos os caminhos locais e imagens embutidas nos documentos alterados/criados aprovados.

## Limitações conhecidas

- O histórico Git anterior foi preservado sem reescrita por decisão explícita do autor.
- O script `npm run docs:screenshots` requer ambiente gráfico Linux com `tauri-driver`, `WebKitWebDriver`, `ffmpeg` e `tools/sermon-rag/.venv` preparado com o modelo `google/embeddinggemma-300m` em cache local.
- Windows e Android não foram exercitados nesta tarefa (a validação móvel `T05` segue pausada e os benchmarks `T23` seguem pendentes no plano).
