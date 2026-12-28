# Chunking semântico, contextualização e referências bíblicas via `agy` — T18

> Evidência da tarefa **T18** (`E10`) vinculada ao [PRD de busca local em pregações com RAG](../../planejamento/prds/busca-local-em-pregacoes-com-rag.md) e ao [plano de implementação](../../planejamento/plano.md).

## 1. Módulos entregues no worker isolado (`tools/sermon-rag`)

- **Catálogo e validador canônico USFM / BLIVRE:** [bible_canon.py](../../../tools/sermon-rag/sermon_rag/bible_canon.py)
  - Mapeia os 73 códigos USFM de [canon-profiles.json](../../../content/packages/blivre/canon-profiles.json), verificando paridade exata de livro, título em pt-BR, abreviação, capítulos (`1.189`) e versículos (`31.102`) contra os 66 livros publicados em [records.jsonl](../../../content/packages/blivre/records.jsonl) e [manifest.json](../../../content/packages/blivre/manifest.json), além dos limites canônicos dos 7 livros deuterocanônicos (`in_blivre=False`).
  - `normalize_and_filter_bible_references` normaliza versículos únicos (`verse_end = verse_start`), padroniza `label` canônico em pt-BR (ex.: `"Lucas 15:17-20"`, `"João 3:16"`, `"Romanos 8"`), deduplica ocorrências repetidas no mesmo chunk promovendo `"explicit"` sobre `"thematic"` e descarta passagens inexistentes ou com campos inventados sem derrubar o chunk.
- **Isolamento do subprocesso `agy` headless sem TTY:** [agy_client.py](../../../tools/sermon-rag/sermon_rag/agy_client.py)
  - Executa `agy` em diretório temporário vazio por padrão (`isolate_cwd=True`), impedindo o carregamento de regras do repositório (`AGENTS.md`) e o acesso desnecessário à árvore do workspace, combinando `--sandbox`, `--mode plan`, `--disable-slash-commands`, `--output-format json`, `--json-schema` e encerramento completo do grupo de processos (`os.killpg`) em caso de timeout.
- **Cache persistente atômico por hash de lote e telemetria:** [batch_cache.py](../../../tools/sermon-rag/sermon_rag/batch_cache.py)
  - `compute_batch_hash` calcula o SHA-256 canônico sobre versão do prompt, SHA-256 de [chunking_schema.json](../../../tools/sermon-rag/sermon_rag/schemas/chunking_schema.json), metadados do vídeo, limites de tokens, contexto anterior e segmentos-alvo.
  - `ChunkingBatchCache` grava cada lote validado via arquivo temporário + `fsync` + `os.replace`, descarta entradas corrompidas na leitura, bloqueia *links* simbólicos e acumula métricas em `ChunkingTelemetry` (`batches_total`, `cache_hits`, `agy_calls`, `retries`, `discarded_references`, `duration_ms` e `TokenUsage`).
- **Chunking semântico em lotes deslizantes (*LumberChunker*) e integração:** [llm_chunking.py](../../../tools/sermon-rag/sermon_rag/llm_chunking.py) e [chunking.py](../../../tools/sermon-rag/sermon_rag/chunking.py)
  - `AgyChunkBoundaryProvider` envia lotes numerados com janela vizinha somente-leitura, desliza o próximo lote a partir do `segment_start_id` do último subtópico aberto na borda da janela e absorve caudas residuais curtas no lote final.
  - `validate_and_normalize_batch_output` exige cobertura contígua e sem lacunas de `sA..sB` e valida o comprimento de `context_description` (alvo ~30–60 tokens, sem listas de keywords abertas).
  - Controla concorrência por semáforo (`max_concurrency=1` por padrão), aplica retries limitados injetando feedback estrutural de correção no prompt e, esgotadas as tentativas, lança `SermonChunkingError` explícita preservando em cache os lotes anteriores concluídos, **sem fallback silencioso** para o modo determinístico.
  - `SermonChunkingService.with_agy(...)` conecta o provedor (`--effort low` padrão para baixa latência estrutural) ao montador determinístico da `T17` (overlap 30–60 tokens, trava de teto e prova de perda zero sobre `text_original`).

## 2. Verificações executadas e telemetria medida no Fedora 44

- **Smoke test real com `agy 1.6.4` headless sem TTY (`TBS_RUN_LIVE_AGY_TESTS=1`):** executado sobre a extração temporizada [youtube-PrdG01Lc15X](../../../tests/fixtures/sermon-rag/extractions/youtube-PrdG01Lc15X):
  - **1ª execução (fria, via `agy`):** `1` lote, `1` chamada (`retries=0`, `num_turns=1`), `duration_ms=9005,18 ms`, `input_tokens=13933`, `output_tokens=466`, `thinking_tokens=0`, `total_tokens=14399`; separou `s1..s3` (arrependimento em `Lucas 15:17-20` `explicit`) e `s4..s5` (com overlap `s3` → `s3..s5`, recepção graciosa em `Lucas 15:20` `explicit` e `Efésios 2:8-9` `thematic`), com `context_description` de ~50–52 tokens e reconstrução integral sem perda.
  - **2ª execução (quente, via cache de lote):** `cache_hits=1`, `agy_calls=0`, `duration_ms=0,219 ms`, resultado idêntico campo a campo.
- **Suíte completa do worker Python (`22/22` testes aprovados):** [test_llm_chunking_and_canon.py](../../../tools/sermon-rag/tests/test_llm_chunking_and_canon.py), [test_ingestion_and_chunking.py](../../../tools/sermon-rag/tests/test_ingestion_and_chunking.py) e [test_contracts_and_env.py](../../../tools/sermon-rag/tests/test_contracts_and_env.py).
- **Contratos TypeScript, tipagem, lint e build:** `node --test tests/sermon-rag-contracts.test.mjs`, `npm run check` e `npm run build` aprovados sem avisos.

## 3. Limitações conhecidas (escopo das próximas tarefas)

- A geração de vetores 768D reais em CPU com `google/embeddinggemma-300m` (e seu tokenizador oficial) e a gravação atômica + índice FTS/BM25 em português no LanceDB pertencem à `T19` (`E11`).
- Nenhum fluxo visual do aplicativo desktop Tauri foi alterado no épico `E10`; a integração de UI e automação WebKitGTK no Fedora ocorrerá na `T22` (`E12`).
