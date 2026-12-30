# Plano de implementação

**Prioridade atual:** entregar a busca local em pregações com RAG no PC e refinar as funcionalidades desktop existentes. Cada incremento depende de autorização específica do usuário e conserva o ID original. Abaixo estão o checklist único vigente e as evidências de entregas anteriores.

## PRDs

- [Busca local em pregações com RAG](prds/busca-local-em-pregacoes-com-rag.md) — vinculado aos épicos `E10`–`E12` (`T16`–`T23`).

## Planejado

- [x] **E10 — Base, ingestão e chunking semântico de pregações** ([PRD](prds/busca-local-em-pregacoes-com-rag.md))
  - [x] **T16 — Auditoria de integração, ambiente local e contratos do RAG.** Inspecionar pontos de integração no repositório (Tauri/Rust, contratos TypeScript, UI e worker Python isolado), validar `agy` headless sem TTY com JSON Schema no Fedora 44, preparar ambiente isolado com versões travadas (`lancedb`, `sentence-transformers`, `torch` CPU) e definir contratos e fixtures temporizadas verificáveis (`TranscriptSegment`, `Chunk`, `BibleReference`, `SearchHit`, `Citation`, `Answer`). [Auditoria e contratos](../engenharia/evidencias/auditoria-rag-t16.md).
  - [x] **T17 — Ingestão de transcrições, original imutável e montador de chunks.** Ler `.vtt` e `manifest.json` das extrações locais (obtendo `video_id`, `video_title` e `preacher_name` automaticamente do canal/publicador), rejeitar timestamps inválidos, preservar `text_original` separado de `text_clean`, calcular `source_hash` para idempotência, pré-agrupar micro-legendas em segmentos numerados (`s1..sN`) e implementar o montador por IDs com `overlap` (30–60 tokens), trava de teto e perda zero (incluindo modo determinístico isolado para baseline de benchmark). [Ingestão e montador de chunks](../engenharia/evidencias/ingestao-chunking-t17.md) e [refino para VTTs pt-orig do YouTube em 30/12/2026](../engenharia/evidencias/ingestao-chunking-t17.md#refino-para-legendas-automáticas-pt-orig-do-youtube-em-30122026).
  - [x] **T18 — Chunking semântico, contextualização e referências bíblicas via `agy`.** Enviar lotes deslizantes numerados ao `agy` headless para separar subtópicos/argumentos autocontidos (`segment_start_id`, `segment_end_id`), gerar `topic`, `context_description` curta (~30–60 tokens) e extrair `bible_references` (`book_id` USFM compatível com a BLIVRE, capítulo, versículos e `mention_type`). Validar continuidade sem lacunas e existência real das passagens no cânon bíblico, com cache por hash de lote, timeout, retries e falha explícita retomável sem fallback silencioso. [Chunking semântico via agy](../engenharia/evidencias/chunking-agy-t18.md).
- [x] **E11 — Indexação híbrida local e recuperação em pregações** ([PRD](prds/busca-local-em-pregacoes-com-rag.md))
  - [x] **T19 — Embeddings locais 768D (`EmbeddingGemma 300M`) e persistência no LanceDB.** Integrar `google/embeddinggemma-300m` em CPU com prefixos oficiais de documento/consulta, pequenos lotes compatíveis com 15 GiB de RAM e zero truncamento silencioso, mantendo versionamento de índice (`index_version`). Gravar metadados, vetores 768D e índice FTS/BM25 em português (*stemming* e *ASCII folding* sobre `text_search`) no LanceDB embutido, com atualização e remoção atômicas por `video_id`. [Embeddings 768D e LanceDB](../engenharia/evidencias/embeddings-lancedb-t19.md).
  - [x] **T20 — Recuperação híbrida (BM25 + vetor + RRF) e deduplicação.** Executar busca léxica e similaridade vetorial em paralelo, fundir rankings por RRF, deduplicar trechos vizinhos sobrepostos pelo overlap e retornar os top-k chunks com proveniência completa (`video_id`, `video_title`, `preacher_name`, `start_sec`, `end_sec`, `bible_references` e `text_original`), testando cada rota isolada e combinada. [Recuperação híbrida e deduplicação](../engenharia/evidencias/recuperacao-hibrida-t20.md).
- [ ] **E12 — Síntese verificada, interface de busca e avaliação do RAG** ([PRD](prds/busca-local-em-pregacoes-com-rag.md))
  - [x] **T21 — Síntese via `agy` headless, validador determinístico de citações e recusa.** Enviar somente os `text_original` recuperados ao `agy` com JSON Schema estrito, sem ferramentas externas nem loops agênticos. Validar todos os `chunk_id` citados contra o lote enviado, resolver `start_sec` e `end_sec` diretamente do banco, permitir no máximo uma tentativa controlada de correção sem nova busca e recusar explicitamente quando faltar evidência ou persistir falha. [Síntese verificada e validação de citações](../engenharia/evidencias/sintese-validacao-t21.md).
  - [x] **T22 — Integração da busca e indexação ao aplicativo desktop.** Integrar ao aplicativo Tauri no Fedora (seguindo [DESIGN.md](../../DESIGN.md) e a fronteira `UI → contrato → adaptador`) a indexação sob demanda e cancelável de gravações locais, a interface de busca com resposta/citações verificadas (ou recusa) e a abertura do trecho temporizado correspondente, cumprindo as verificações obrigatórias e a automação funcional no WebKitGTK. [Integração desktop e busca verificada](../engenharia/evidencias/integracao-desktop-rag-t22.md) e [correção da reabertura do LanceDB em 30/12/2026](../engenharia/evidencias/integracao-desktop-rag-t22.md#correção-da-reabertura-do-schema-pyarrow-no-lancedb-em-30122026).
  - [ ] **T23 — Conjunto de avaliação, benchmarks comparativos e documentação do fluxo.** Construir dataset versionado de 30–50 perguntas anotadas (buscas literais, paráfrases, temas implícitos, referências bíblicas e perguntas sem resposta no acervo), medir Recall@5/10, MRR@10, precisão de citação, taxa de recusa, latência p50/p95, CPU/RAM e consumo de tokens nos cenários `(A) BM25`, `(B) vetor 768D`, `(C) híbrido RRF` e `(D) com/sem contextualização LLM`, registrando evidências e guia do fluxo.
- [x] **E13 — Publicação open source e documentação visual**
  - [x] **T24 — Licenciamento MIT, limpeza dos pacotes NVA, captura automatizada de telas e `README.md`.** Adicionar `LICENSE` MIT (separando créditos CC BY 4.0 da BLIVRE e SIL OFL 1.1 das fontes), remover `content/sources/nva/*.zip` do Git e do disco local, proteger `/content/research/` no `.gitignore`, incluir o ajuste de centralização da leitura em `BibleReader.css`, criar script automatizado para capturar screenshots reais do aplicativo Tauri e estruturar o `README.md` conciso com badges, instalação, guia visual de uso e roadmap. [Preparação open source e README visual](../engenharia/evidencias/publicacao-opensource-t24.md).

## Entregas em uso

- **E02 — Biblioteca e leitura offline** (T02 e T03 entregues, T04 cancelada)
  - [x] **T02 — Preparar pacote bíblico.** Preservar original, origem, créditos, cobertura e revisão. O pacote publicado é BLIVRE. [Manifesto](../../content/packages/blivre/manifest.json) e [conferência das fontes](../historico/acervo-inicial.md#snapshots-e-conferência-t02).
  - [x] **T03 — Leitor offline.** Abrir capítulo, buscar texto, ajustar fonte e retomar a passagem. Preservar a indisponibilidade das referências de edições retiradas. [Testes no Fedora](../engenharia/evidencias/leitor-offline-fedora.md) e [migração para BLIVRE](../historico/decisoes-de-escopo.md#verificação-desta-revisão).
- [x] **T14 (E04) — Baixar mídia.** Selecionar itens, formato e destino. Preservar as faixas pt-BR disponíveis, origem e estado do download, inclusive em cancelamentos. [Verificações da integração](../engenharia/evidencias/integracao-extracao-t14.md#verificações) e [correção do HTTP 403 em 29/12/2026](../engenharia/evidencias/integracao-extracao-t14.md#correção-do-http-403-em-29122026).
- [x] **E09 — Reprodução local e cortes**
  - [x] **T15 — Abrir pasta, assistir e exportar.** Marcar e visualizar o intervalo, exportar MP4 vertical com os tempos da legenda e acompanhar a exportação durante a reprodução. [Conferência no Fedora](../engenharia/evidencias/cortes-verticais.md#conferência-no-fedora-44).

## Pausado

- [ ] **E03 — Validação móvel**
  - [ ] **T05 — Aplicativo completo no Galaxy A20.** Adaptação e validação pausadas em 21/12/2026 para refino no PC. [Decisão](../decisoes.md) e [teste do demonstrador no M32](../engenharia/evidencias/teste-player-m32.md).
    - Na retomada autorizada, instalar o APK completo e testar com Appium e UiAutomator2 em aparelho real. Conferir leitura e busca offline, download com VTT, escolha de pasta, reprodução e exportação.
    - Conferir toque, tela cheia horizontal, legenda, rotação e retorno pelo Voltar preservando posição e estado. Medir memória, responsividade, armazenamento e bateria com mídia identificada. Exercitar interrupções, retomada e pouco espaço.
    - Registrar aparelho, versão do Android/WebView e limites. Conferir instalação e execução nos alvos desktop antes de concluir a validação final.

## Fora da fila atual

- **E04/T08 e T09** foram entregas do piloto de categorização e consulta, retiradas do produto. T14 permanece em uso.
- **T04**, **E05/T10** e **E06/T11** saíram do escopo (dicionários, intercâmbio de pacotes de materiais e descoberta por relações).
- **E07/T13** (outras edições bíblicas) e **E08/T07** (leitura palavra a palavra) permanecem como ideias sem prioridade atual.

Os critérios e resultados das etapas anteriores estão no [planejamento histórico](../historico/plano-implementacao.md).

## Manutenção documental

23/12/2026 — Reorganização do contexto dos agentes. Escopo, plano e decisões têm endereços próprios. Os guias ligam cada fluxo aos respectivos testes. A arquitetura reúne as regras aprovadas para operações de mídia. Conferidos os destinos de 306 links locais e 40 âncoras em 45 documentos. O conteúdo de DESIGN.md foi comparado com a versão anterior e permaneceu idêntico.
