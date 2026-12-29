# Ambiente e verificações

Execute os comandos na raiz do repositório, com o Node de [.nvmrc](../../.nvmrc), Rust/Cargo e a CLI Tauri 2. Para preparar uma máquina Fedora, consulte os [pacotes nativos e a instalação da CLI](evidencias/preparacao-ambiente.md#pacotes-nativos-do-fedora). Se o rustup estiver instalado fora do PATH do terminal, carregue `. "$HOME/.cargo/env"`.

## Instalar e abrir no Fedora

```sh
npm ci
npm run desktop:dev
```

O downloader usa Python, yt-dlp e Deno. O exportador usa Pillow, FFprobe e FFmpeg com suporte a legendas e H.264. O WebKitGTK precisa dos codecs da mídia. [Instalação do núcleo de mídia](../../tools/material-extraction/README.md#entrada-anterior-e-dependências)

## Verificar uma mudança

Execute as verificações obrigatórias do [AGENTS.md](../../AGENTS.md). Na raiz:

```sh
npm run check
npm run build
```

Para mudanças nativas e para gerar o executável usado na automação Fedora:

```sh
cargo fmt --manifest-path src-tauri/Cargo.toml -- --check
cargo check --manifest-path src-tauri/Cargo.toml --locked
cargo clippy --manifest-path src-tauri/Cargo.toml --locked --all-targets -- -D warnings
cargo test --manifest-path src-tauri/Cargo.toml --locked --features tauri/custom-protocol
npm run desktop:build -- --debug --no-bundle -- --locked -j 2
```

| Mudança | Suítes pertinentes na raiz |
| --- | --- |
| Player, legenda ou exportação | `node --test tests/player-time.test.mjs`, `PYTHONPATH=tools/material-extraction python3 -B -m unittest discover -s tools/material-extraction/tests -p test_clips.py`, [automação do player](../../tests/clips-fedora.mjs) |
| Download | `PYTHONPATH=tools/material-extraction python3 -B -m unittest discover -s tools/material-extraction/tests`, [automação Tauri com fonte controlada](evidencias/integracao-extracao-t14.md#verificações) |
| Bíblia | `node --test tests/resolve-passage.test.mjs`, testes Rust do leitor e [automação offline no Fedora](evidencias/leitor-offline-fedora.md#reprodução-no-fedora). Para preparação do pacote, `python3 -B -m unittest discover -s tests/preparation` |
| Organização das abas | `node --test tests/workspace.test.mjs` e fluxo da funcionalidade afetada no Tauri |
| Busca em pregações (RAG) | `node --test tests/sermon-rag-contracts.test.mjs`, `PYTHONPATH=tools/sermon-rag tools/sermon-rag/.venv/bin/python -B -m unittest discover -s tools/sermon-rag/tests`, `bwrap --unshare-net --bind / / --dev-bind /dev /dev node tests/sermon-search-fedora.mjs` ([ambiente do worker](../../tools/sermon-rag/README.md)) |

As suítes funcionais no Fedora usam uma sessão gráfica. O WebdriverIO envia ações ao tauri-driver, que usa o WebKitWebDriver para controlar o WebView WebKitGTK do executável Tauri. Os testes de domínio em Node, de mídia em Python e de banco em Rust podem rodar separadamente. Para o player em um executável recém-compilado, com as ferramentas no PATH e Bubblewrap disponível:

```sh
bwrap --unshare-net --bind / / --dev-bind /dev /dev node tests/clips-fedora.mjs
```

Para a conferência manual do mesmo build, execute `./src-tauri/target/debug/the-bible-system`. O bundle de distribuição está desativado. Os [testes e pré-requisitos do demonstrador Android](../../tests/mobile-player/README.md) ficam disponíveis para consulta durante a pausa da T05.
