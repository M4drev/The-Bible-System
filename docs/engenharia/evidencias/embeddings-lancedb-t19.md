# Embeddings locais 768D (`EmbeddingGemma 300M`) e persistência no LanceDB — T19

> Evidência da tarefa **T19** (`E11`) vinculada ao [PRD de busca local em pregações com RAG](../../planejamento/prds/busca-local-em-pregacoes-com-rag.md) e ao [plano de implementação](../../planejamento/plano.md).

## 1. Módulos entregues no worker isolado (`tools/sermon-rag`)

- **Provedor local de embeddings 768D em CPU sem truncamento silencioso:** [embeddings.py](../../../tools/sermon-rag/sermon_rag/embeddings.py)
  - `SentenceTransformerEmbeddingProvider` carrega `google/embeddinggemma-300m` (`768D`, janela de `2.048` tokens) sob demanda em `device="cpu"` e `torch.inference_mode()`, mantendo perfil explícito separado para `intfloat/multilingual-e5-base` (`768D`, janela de `512` tokens) como baseline/contingência em índices distintos.
  - `format_document_prompt` e `format_query_prompt` aplicam os prefixos assimétricos oficiais (`title: {título|none} | text: {conteúdo}` para documentos e `task: search result | query: {pergunta}` para consultas no EmbeddingGemma; `passage: ` e `query: ` no E5), preservando `ChunkDraft.text_embedding` sem duplicar cabeçalhos.
  - Verifica previamente a contagem real de tokens (`add_special_tokens=True`, `truncation=False`) no tokenizador oficial antes de `encode` e lança `EmbeddingTokenLimitError` quando qualquer item excede a janela física, expondo também `make_token_counter()` para o [chunking.py](../../../tools/sermon-rag/sermon_rag/chunking.py).
  - Processa inferência em lotes pequenos configuráveis (`batch_size=8` padrão, limitado a `<= 64`), valida finitude (`math.isfinite`), dimensão `768` e norma unitária L2 (`float32`), e traduz erros `401`/`403`/cache offline em `EmbeddingModelLoadError` com instrução clara de aceite de licença e `hf auth login` (sem fallback silencioso).
- **Persistência atômica por `video_id`, isolamento de versão e FTS/BM25 em português:** [repository.py](../../../tools/sermon-rag/sermon_rag/repository.py)
  - `LanceDbSearchRepository` isola diretórios por `index_version` (`<base_dir>/<index_version>.lancedb`), bloqueia *path traversal* e *symlinks*, e grava/valida a tabela de guarda `sermon_index_meta` (`index_version`, `embedding_model`, `embedding_dim=768`, `fts_language="Portuguese"`), recusando misturar modelos ou versões no mesmo índice (`IndexCompatibilityError`).
  - Declara schema PyArrow estrito para `sermon_chunks` (com `list<float32>[768]`, `list<string>` em `segment_ids` e `list<struct<...>>` tipado em `bible_references`), validando todos os registros antes da escrita.
  - `upsert_video_chunks` executa substituição atômica em transação única (`merge_insert("chunk_id")` com `when_not_matched_by_source_delete` escopado ao `video_id`), eliminando chunks órfãos quando uma reindexação reduz a contagem de blocos sem afetar outros vídeos; `remove_video` exclui atomicamente por `video_id`.
  - Constrói e mantém o índice invertido `FTS(language="Portuguese", stem=True, ascii_folding=True)` sobre `text_search`, complementado por `normalize_portuguese_fts_query` para cobrir sufixos nominais longos (`-ção`/`-ções`, `-são`/`-sões`) digitados com ou sem acentuação diante da ordem interna `Snowball(Portuguese) -> AsciiFolding` do LanceDB `0.42.1`.
- **Serviço de indexação incremental idempotente:** [indexing.py](../../../tools/sermon-rag/sermon_rag/indexing.py)
  - `SermonVideoIndexer` confere `get_video_source_hash(video_id)` antes de acionar chunking ou inferência CPU (`status="skipped_up_to_date"` quando `source_hash` permanece inalterado), adapta tetos de tokens à janela do provedor (`adapt_chunking_options_for_provider`) e registra telemetria separada (`embedding_ms`, `persist_ms`, `total_ms`).

## 2. Verificações executadas e medições em CPU no Fedora 44

- **Smoke test real 100% offline com `google/embeddinggemma-300m` em CPU (`bwrap --unshare-net` + `HF_HUB_OFFLINE=1` + `TBS_RUN_LIVE_EMBEDDING_TESTS=1`):** executado no Fedora 44 (CPU x86_64 sem CUDA) sobre a extração [youtube-PrdG01Lc15X](../../../tests/fixtures/sermon-rag/extractions/youtube-PrdG01Lc15X):
  - **Carregamento do cache local + indexação completa (`load+index`):** `2.659,7 ms`
  - **Inferência CPU dos chunks (`embed_chunks`, 2 vetores 768D):** `756,8 ms` (`batch_size=4`, norma L2 `~1,0`)
  - **Transação atômica + atualização FTS no LanceDB (`persist`):** `32,0 ms`
  - **Inferência CPU por pergunta (`query_embed`):** `112,3 ms`–`125,9 ms`
  - **Pico de memória RSS do processo (`peak_rss`):** `1.401,3 MiB` (~1,37 GiB na primeira carga offline; `1.595,1 MiB` na rodada inicial com download de 1,21 GB), mantendo ampla folga nos 15 GiB de RAM.
  - **Recuperação validada nos índices reais:** consultas semânticas em linguagem natural ranquearam em 1º lugar os respectivos chunks (`PrdG01Lc15X_0001` para arrependimento em Lucas 15 e `PrdG01Lc15X_0002` para salvação pela graça em Efésios 2:8-9); consulta FTS `"prodigos arrependimentos"` recuperou `PrdG01Lc15X_0001`; entrada acima de `2.048` tokens (`5.602` tokens reais) foi bloqueada com `EmbeddingTokenLimitError`.
- **Suíte completa do worker Python (`27` testes executados + `1` teste live do `agy` da `T18` opcional):** [test_embeddings_and_lancedb.py](../../../tools/sermon-rag/tests/test_embeddings_and_lancedb.py), [test_llm_chunking_and_canon.py](../../../tools/sermon-rag/tests/test_llm_chunking_and_canon.py), [test_ingestion_and_chunking.py](../../../tools/sermon-rag/tests/test_ingestion_and_chunking.py) e [test_contracts_and_env.py](../../../tools/sermon-rag/tests/test_contracts_and_env.py) aprovados.
- **Contratos TypeScript, tipagem, lint e build:** `node --test tests/sermon-rag-contracts.test.mjs`, `npm run check` e `npm run build` aprovados sem avisos.

## 3. Limitações conhecidas (escopo das próximas tarefas)

- `LanceDbSearchRepository.search(...)` permanece reservado para a `T20` (`E11`), que implementará a busca paralela `BM25 + vetor`, a fusão de rankings por **RRF** e a deduplicação de trechos vizinhos sobrepostos pelo `overlap`.
- Nenhum fluxo visual do aplicativo desktop Tauri foi alterado nesta etapa; a integração de UI e automação funcional WebKitGTK no Fedora ocorrerá na `T22` (`E12`).
