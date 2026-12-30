# The Bible System

![Status: Open Source](https://img.shields.io/badge/STATUS-OPEN%20SOURCE-2ea043?style=for-the-badge)
![License: MIT](https://img.shields.io/badge/LICENSE-MIT-f1c40f?style=for-the-badge)
![Platform: Linux | Windows](https://img.shields.io/badge/PLATFORM-LINUX%20%7C%20WINDOWS-8a8a8a?style=for-the-badge)
![Tauri: v2](https://img.shields.io/badge/TAURI-V2-24c8db?style=for-the-badge)
![Python: v3.11+](https://img.shields.io/badge/PYTHON-V3.11%2B-007ec6?style=for-the-badge)

Estação desktop de estudo bíblico criada para garantir **acesso a conteúdos bíblicos de qualidade mesmo offline**, pensada para cenários de internet limitada, instável ou indisponível.

Reúne leitura e busca local da **Bíblia Livre (BLIVRE)**, download de palestras do YouTube com legendas `.vtt` em português, player local com exportação de **cortes verticais `9:16`** e **busca híbrida (RAG)** sobre transcrições de pregações com citações temporizadas verificadas.

> **Estado da execução offline:** leitura bíblica, reprodução de mídia, exportação de cortes e busca híbrida de trechos (`LanceDB` + embeddings `EmbeddingGemma 300M` 768D em CPU + `BM25`) já rodam localmente. No momento, apenas a segmentação semântica contextual e a síntese de respostas do RAG utilizam IA em nuvem via CLI (`agy`) — a migração para **IA 100% local** com suporte a grandes acervos offline já está no [Roadmap](#roadmap).

![Área de estudo com Bíblia Livre e Busca em Pregações via RAG](docs/assets/screenshots/01-workspace-rag.png)

---

## Como usar

A área de estudo organiza painéis lado a lado (arraste abas, divida painéis ou alterne com `F6`):

### 1. Baixar mídia e transcrições (`Baixar mídia`)

1. Clique em **Baixar mídia**, cole links de vídeos ou playlists do YouTube e escolha a pasta de destino.
2. Defina o formato de **Áudio** (original ou MP3) e **Vídeo** (até `1080p` ou **Não baixar vídeo** para economizar espaço mantendo áudio + legendas).
3. Clique em **Consultar links e formatos**, revise os itens selecionados, as faixas VTT `pt-BR` disponíveis (publicadas e automáticas separadas) e o espaço livre antes de clicar em **Baixar arquivos**.

![Tela Baixar mídia com seleção de playlist e estimativa de espaço](docs/assets/screenshots/03-baixar-midia.png)

### 2. Pesquisar nas pregações com citações verificadas (`Buscar pregações`)

1. Abra **Buscar pregações**, informe a pasta das gravações baixadas e clique em **Indexar pasta** (cancelável a qualquer momento).
2. Digite uma pergunta, tema ou referência bíblica (ex.: `Lucas 15:17-20 o que significa cair em si?`).
3. Use **Só buscar trechos** para recuperação híbrida local imediata (`BM25 + vetor 768D + RRF`) ou **Perguntar com síntese** para obter uma resposta fundamentada exclusivamente nos trechos originais verificados no banco (ou recusa explícita quando o acervo não cobre o assunto).

### 3. Assistir localmente e exportar cortes verticais (`Materiais`)

1. Clique em **Abrir trecho** diretamente em uma citação da busca (ou em **Materiais → Abrir pasta…** para abrir qualquer gravação local).
2. Acompanhe o vídeo ou áudio com legenda sincronizada (`Espaço` pausa/reproduz, `←`/`→` deslocam 5s).
3. Ajuste **Início**, **Fim** e **Texto âncora** na barra lateral e clique em **Exportar MP4 com legenda** para gerar o corte vertical `720 × 1280` (`9:16`, H.264/AAC) na subpasta `Cortes/` sem interromper a reprodução.

![Player local sincronizado com a legenda e estúdio de corte vertical 9:16](docs/assets/screenshots/02-player-cortes.png)

### 4. Ler e buscar na Bíblia offline (`＋ Bíblia`)

1. Selecione cânon, livro e capítulo na **BLIVRE** (66 livros e 31.102 versículos no SQLite local, sem depender de rede).
2. Abra quantas abas bíblicas quiser lado a lado para comparar passagens, pesquisar termos em toda a Bíblia, ajustar o tamanho da fonte (`A-` / `A+`) e alternar entre **tema escuro e claro** (`☼` / `☾`).

![Leitura e busca instantânea na BLIVRE offline em tema claro](docs/assets/screenshots/04-biblia-offline-claro.png)

---

## Como instalar

### Pré-requisitos

- **Node.js `24.x`** (veja [`.nvmrc`](.nvmrc)) e **npm**
- **Rust / Cargo** e dependências nativas do **Tauri 2** (no Linux/Fedora: `webkit2gtk4.1-devel`, `gtk3-devel`, `librsvg2-devel`, `openssl-devel`, `patchelf`)
- **Python `3.11+`**, **FFmpeg / FFprobe** (com `libx264` e legendas) e **Deno** (usado pelo `yt-dlp`)
- **Para o RAG (`Buscar pregações`):**
  - Primeiro download do modelo local [`google/embeddinggemma-300m`](https://huggingface.co/google/embeddinggemma-300m) via Hugging Face (depois funciona em cache offline em CPU).
  - CLI `agy` autenticada no `PATH` apenas quando usar indexação contextual por LLM ou **Perguntar com síntese**.

Consulte os pacotes exatos do sistema em [`docs/engenharia/ambiente.md`](docs/engenharia/ambiente.md).

### Passo a passo

```sh
# 1. Clonar o repositório e instalar dependências do aplicativo
git clone https://github.com/M4drev/The-Bible-System.git
cd The-Bible-System
npm ci

# 2. Instalar dependências Python do downloader e exportador de cortes
python3 -m pip install --user -r tools/material-extraction/requirements.txt

# 3. Preparar o ambiente Python isolado do worker RAG (CPU-only)
python3 -m venv tools/sermon-rag/.venv
tools/sermon-rag/.venv/bin/python -m pip install --upgrade --only-binary=:all: pip
tools/sermon-rag/.venv/bin/python -m pip install --only-binary=:all: -r tools/sermon-rag/requirements.txt

# 4. Abrir o aplicativo em modo de desenvolvimento
npm run desktop:dev
```

Para compilar e executar o binário nativo local sem instalador de pacote:

```sh
npm run desktop:build -- --debug --no-bundle -- --locked -j 2
./src-tauri/target/debug/the-bible-system
```

> **Dica para testar rápido:** você pode testar a aba **Buscar pregações** imediatamente apontando para a fixture incluída em `tests/fixtures/sermon-rag/extractions`.

---

## Verificação e captura de telas

```sh
# Tipagem TypeScript, lint e build de produção do frontend
npm run check
npm run build

# Testes de domínio (Node), núcleo de mídia (Python), worker RAG (Python) e núcleo nativo (Rust)
node --test tests/*.test.mjs
PYTHONPATH=tools/material-extraction python3 -B -m unittest discover -s tools/material-extraction/tests
PYTHONPATH=tools/sermon-rag tools/sermon-rag/.venv/bin/python -B -m unittest discover -s tools/sermon-rag/tests
cargo test --manifest-path src-tauri/Cargo.toml --locked --features tauri/custom-protocol

# Regerar automaticamente os screenshots deste README contra o binário Tauri real
npm run docs:screenshots
```

*(A captura automatizada requer `tauri-driver` e `WebKitWebDriver` instalados na sessão gráfica Linux).*

---

## Roadmap

- [x] Leitor bíblico offline (**BLIVRE**), downloader YouTube com legendas VTT `pt-BR` e player local com exportação de cortes verticais `9:16`.
- [x] Documentação modular de arquitetura, decisões e fluxos operacionais.
- [x] **RAG híbrido local em pregações:** `LanceDB` embutido, embeddings 768D (`EmbeddingGemma 300M`), `BM25` + vetor + `RRF`, validação determinística de citações e abertura direta do trecho no player.
- [x] Preparação open source (MIT), automação de screenshots reais e documentação de uso.
- [ ] **Materiais de exemplo prontos para teste:** disponibilizar pacote inicial com 3 estudos completos para experimentação imediata.
- [ ] **Higienização seletiva de transcrições e auditoria determinística:** filtrar apenas marcações de ruído entre colchetes (como `[música]` e `[risadas]`) na camada de busca/embedding — preservando menções reais à palavra `"música"` na fala — e auditar de ponta a ponta a resolução determinística de `video_id` e timestamps.
- [ ] **Benchmark CLI e otimização de tokens do RAG (`T23`):** pipeline via terminal sobre pregações longas (~1h) para medir contexto enviado, cortar consumo excessivo de tokens, comparar dimensões de embeddings, rotas e taxas de acerto/recusa (`insufficient_evidence`), gerando relatório com métricas e gráficos.
- [ ] **Roteamento eficiente e IA 100% local:** combinar modelo forte na categorização com modelo leve na síntese, testar APIs gratuitas e modelos locais sob demanda (usando a RAM livre apenas durante busca/indexação) e avaliar modelo ajustado para temas bíblicos.
- [ ] **Dados bíblicos abertos, mapas e relações:** integrar bases abertas com mapas e contextos históricos vinculados a capítulos e passagens via embeddings para enriquecer as consultas.
- [ ] **Consolidação arquitetural e Bible Forge 100% local:** enxugar a integração entre `src/`, `src-tauri/` e `tools/` e evoluir para um *Forge* dedicado à Bíblia integrado ao RAG e a grandes acervos totalmente offline.

---

## Documentação do projeto

- [Escopo do produto](docs/escopo.md) e [Plano de implementação](docs/planejamento/plano.md)
- [Arquitetura e fronteiras técnicas](docs/engenharia/arquitetura.md) e [Ambiente e suítes de teste](docs/engenharia/ambiente.md)
- Guias por fluxo: [Baixar mídia](docs/guias/baixar-midia.md) · [Player e cortes](docs/guias/player-e-cortes.md) · [Leitor BLIVRE](docs/guias/biblia-blivre.md)
- [Instruções para agentes e contribuidores (`AGENTS.md`)](AGENTS.md)

---

## Licença e créditos

- **Código-fonte:** distribuído sob a licença **[MIT](LICENSE)** (`Copyright (c) 2026 Matheus`). Conteúdos de terceiros empacotados estão listados em [NOTICE](NOTICE).
- **Texto bíblico empacotado — Bíblia Livre (BLIVRE):** edição Textus Receptus (2018), © Diego Santos, Mario Sérgio e Marco Teles, distribuída sob **[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)** — consulte [`content/packages/blivre/credits.txt`](content/packages/blivre/credits.txt).
- **Fontes tipográficas de exportação (IBM Plex):** distribuídas sob **SIL Open Font License 1.1** ([`IBM-Plex-OFL.txt`](tools/material-extraction/material_extraction/fonts/IBM-Plex-OFL.txt)).
