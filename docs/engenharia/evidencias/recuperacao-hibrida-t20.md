# Recuperação híbrida (`BM25 + vetor + RRF`) e deduplicação de overlap — T20

> Evidência da tarefa **T20** (`E11`) vinculada ao [PRD de busca local em pregações com RAG](../../planejamento/prds/busca-local-em-pregacoes-com-rag.md) e ao [plano de implementação](../../planejamento/plano.md).

## 1. Módulos entregues no worker isolado (`tools/sermon-rag`)

- **Fusão de rankings por RRF, deduplicação de overlap e serviço de busca:** [retrieval.py](../../../tools/sermon-rag/sermon_rag/retrieval.py)
  - `fuse_rankings_rrf(lexical_hits, vector_hits, *, rrf_k=60)` funde rankings BM25 e vetoriais 768D pela fórmula `score = Σ 1 / (k + rank)` (`DEFAULT_RRF_K = 60`), preservando em cada `SearchHit` a proveniência individual das rotas (`lexical_rank`, `vector_rank`, `lexical_score`, `vector_score`) e aplicando desempate total determinístico (score RRF → consenso em duas rotas → menor rank individual → menor `lexical_rank` → maior `vector_score` → `(video_id, start_sec, chunk_id)`).
  - `compute_chunk_overlap_ratio`, `chunks_overlap` e `deduplicate_overlapping_hits` aplicam *Non-Maximum Suppression* (NMS) guloso escopado por `video_id`, suprimindo vizinhos sobrepostos pelo `overlap` (interseção de `segment_ids` ou interseção temporal estrita `> 1 ms`) sem penalizar vídeos distintos nem chunks adjacentes sem overlap cujas legendas apenas encostam (`end_sec == next.start_sec`), e mantendo intactos `text_original`, `start_sec` e `end_sec` canônicos do chunk vencedor.
  - `SermonSearchService` e `RetrievalResult` orquestram `EmbeddingProvider` + `SearchRepository` nos modos `"lexical_bm25"` (zero chamadas ao modelo de embedding, `embedding_ms = 0.0`), `"vector"` e `"hybrid_rrf"`, separando `embedding_ms` (inferência CPU da pergunta) de `search_ms` (consultas ao LanceDB) para evitar contenção de threads entre PyTorch e Rayon/LanceDB.
- **Busca paralela e pré-filtros seguros no LanceDB:** [repository.py](../../../tools/sermon-rag/sermon_rag/repository.py) e [contracts.py](../../../tools/sermon-rag/sermon_rag/contracts.py)
  - `LanceDbSearchRepository.search(query: SearchQuery)` valida `SearchQuery`, `SearchFilters` e vetores 768D finitos na fronteira (mesmo em tabela vazia), ajusta `effective_pool = max(query.candidate_pool_size, query.top_k)` e, no modo `"hybrid_rrf"`, executa simultaneamente `_search_lexical_candidates` (`normalize_portuguese_fts_query` + FTS pt-BR) e `_search_vector_candidates` (`cosine`) em `ThreadPoolExecutor(max_workers=2)`, seguidos de `fuse_rankings_rrf` e `deduplicate_overlapping_hits(..., top_k=query.top_k)`.
  - `_resolve_filter_where_clause` aplica `where(..., prefilter=True)` antes do `limit` tanto para colunas escalares (`video_id`, `preacher_name` com escape SQL seguro) quanto para referências bíblicas USFM (`book_id` e `chapter` resolvidos sobre `bible_references` via projeção leve de `chunk_id`).
  - Consultas sem tokens alfanuméricos no FTS (apenas pontuação/símbolos) retornam lista léxica vazia sem erro de sintaxe, permitindo que a rota vetorial sustente o modo híbrido.
  - `SearchHit.to_dict()` em [contracts.py](../../../tools/sermon-rag/sermon_rag/contracts.py) espelha `validateSearchHit` de [contracts.ts](../../../src/features/sermon-search/domain/contracts.ts), expondo sempre `text_original` imutável sem vazar `context_description` ou cabeçalhos de busca.

## 2. Verificações executadas e medições em CPU no Fedora 44

- **Suíte determinística das rotas isoladas, combinada, filtros e deduplicação:** [test_hybrid_retrieval.py](../../../tools/sermon-rag/tests/test_hybrid_retrieval.py)
  - Rota `"lexical_bm25"` isolada (flexões/acentos pt-BR, pregador, versículos, deduplicação na zona de overlap e `0` chamadas ao encoder);
  - Rota `"vector"` isolada (paráfrases semânticas 768D sem palavras em comum com o texto indexado);
  - Rota `"hybrid_rrf"` combinada (paralelismo real comprovado por `threading.Barrier(2)` em duas threads, promoção por consenso RRF `k=60`, paridade numérica com `contracts_golden.json` `2 / 61 ≈ 0,032787`, desempate determinístico e resiliência com FTS vazio);
  - Pré-filtros `video_ids`, `preacher_names` (incluindo apóstrofo), `book_id` e `chapter` USFM testados com `candidate_pool_size=1` (`prefilter=True`).
- **Smoke test real 100% offline com `google/embeddinggemma-300m` em CPU (`bwrap --unshare-net` + `HF_HUB_OFFLINE=1` + `TBS_RUN_LIVE_EMBEDDING_TESTS=1`):** executado no Fedora 44 sobre a fixture [youtube-PrdG01Lc15X](../../../tests/fixtures/sermon-rag/extractions/youtube-PrdG01Lc15X) (chunks sobrepostos em `s3`) + sermão adicional em Romanos 8:
  - **Busca léxica isolada (`lexical_bm25`):** `embedding_ms = 0,0 ms`, `search_ms = 8,72 ms` (deduplicando o vizinho sobreposto em `s3`).
  - **Busca vetorial isolada (`vector`, 768D):** `embedding_ms = 158,7 ms`, `search_ms = 13,24 ms` (recuperando `Rom08Consolo_0001` por paráfrase semântica).
  - **Busca híbrida combinada (`hybrid_rrf`, BM25 + vetor em paralelo + RRF + deduplicação):** `embedding_ms = 148,8 ms`, `search_ms = 20,30 ms`, `total_ms = 169,3 ms` (`PrdG01Lc15X_0001` em `#1` nas duas rotas com `score = 0,032787`, suprimindo `PrdG01Lc15X_0002` pelo overlap `s3`).
  - **Pico de memória RSS (`peak_rss`):** `1.377,4 MiB` (~1,35 GiB), dentro da margem segura para 15 GiB de RAM.
- **Suíte completa Python + conformidade TypeScript, lint e build:** `32` testes do worker Python, validação cruzada JSON Python → `validateSearchHit` TypeScript nas 3 rotas, `node --test tests/sermon-rag-contracts.test.mjs`, `npm run check` e `npm run build` aprovados sem avisos.

## 3. Limitações conhecidas (escopo do épico `E12`)

- A síntese estruturada sobre `text_original` via `agy` headless, a validação determinística pós-LLM de citações/timestamps e a política de recusa pertencem à `T21` (`E12`).
- Nenhum fluxo visual do aplicativo desktop Tauri foi alterado no épico `E11`; a interface desktop e a automação funcional WebKitGTK no Fedora ocorrerão na `T22` (`E12`).
