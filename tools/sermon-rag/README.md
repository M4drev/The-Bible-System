# Sermon RAG (`tools/sermon-rag`)

Worker Python isolado para ingestão de transcrições `.vtt`, chunking semântico,
embeddings locais de 768 dimensões (`EmbeddingGemma 300M`), indexação híbrida
no LanceDB (BM25 em português + similaridade vetorial + RRF) e síntese
verificada via Antigravity CLI (`agy`).

Este pacote é independente de `tools/material-extraction` para manter o núcleo
de download leve.

## Preparar ambiente isolado (Fedora 44 / CPU-only)

Na raiz do repositório:

```sh
python3 -m venv tools/sermon-rag/.venv
tools/sermon-rag/.venv/bin/python -m pip install --upgrade --only-binary=:all: pip
tools/sermon-rag/.venv/bin/python -m pip install --only-binary=:all: -r tools/sermon-rag/requirements.txt
```

## Executar testes do worker

Suíte determinística rápida (sem rede):

```sh
PYTHONPATH=tools/sermon-rag tools/sermon-rag/.venv/bin/python -B -m unittest discover -v -s tools/sermon-rag/tests
```

Smoke test real do `google/embeddinggemma-300m` em CPU + LanceDB (requer aceite prévio da licença Gemma em `https://huggingface.co/google/embeddinggemma-300m` e login via `tools/sermon-rag/.venv/bin/hf auth login` na primeira execução):

```sh
TBS_RUN_LIVE_EMBEDDING_TESTS=1 PYTHONPATH=tools/sermon-rag tools/sermon-rag/.venv/bin/python -B -m unittest -v tools/sermon-rag/tests/test_embeddings_and_lancedb.py tools/sermon-rag/tests/test_hybrid_retrieval.py
```

## Inspecionar ingestão e chunking manualmente

Extração de segmentos (`s1..sN`) a partir do `.vtt` e `manifest.json`:

```sh
PYTHONPATH=tools/sermon-rag tools/sermon-rag/.venv/bin/python -B -c 'import json, pathlib, sermon_rag as sr; doc = sr.LocalExtractionTranscriptSource().load_from_extraction_folder(pathlib.Path("tests/fixtures/sermon-rag/extractions/youtube-PrdG01Lc15X")); print(json.dumps({"video_id": doc.video_id, "video_title": doc.video_title, "preacher_name": doc.preacher_name, "segments": [s.to_dict() for s in doc.segments]}, ensure_ascii=False, indent=2))'
```

Chunking semântico, contextualização e referências USFM via `agy` headless (com cache local por hash de lote):

```sh
PYTHONPATH=tools/sermon-rag tools/sermon-rag/.venv/bin/python -B -c 'import json, pathlib, tempfile, sermon_rag as sr; from sermon_rag.ports import ChunkingOptions; doc = sr.LocalExtractionTranscriptSource().load_from_extraction_folder(pathlib.Path("tests/fixtures/sermon-rag/extractions/youtube-PrdG01Lc15X")); svc = sr.SermonChunkingService.with_agy(cache_dir=pathlib.Path(tempfile.gettempdir()) / "tbs-rag-cache"); chunks = svc.build_chunks(doc, ChunkingOptions(mode="llm_contextual", index_version="v1", target_min_tokens=40, target_max_tokens=90)); print(json.dumps({"telemetry": svc.last_telemetry.__dict__ if svc.last_telemetry else None, "chunks": [{"chunk_id": c.chunk_id, "segment_ids": list(c.segment_ids), "topic": c.topic, "context_description": c.context_description, "bible_references": [r.to_dict() for r in c.bible_references]} for c in chunks]}, default=lambda o: o.__dict__, ensure_ascii=False, indent=2))'
```

Smoke test real de chunking e síntese verificada via `agy` headless sem TTY (requer `agy` autenticado na máquina):

```sh
TBS_RUN_LIVE_AGY_TESTS=1 PYTHONPATH=tools/sermon-rag tools/sermon-rag/.venv/bin/python -B -m unittest -v tools/sermon-rag/tests/test_synthesis_and_citations.py
```

## Indexar embeddings 768D (`EmbeddingGemma 300M`) e executar busca híbrida (BM25 + vetor + RRF)

```sh
PYTHONPATH=tools/sermon-rag tools/sermon-rag/.venv/bin/python -B -c 'import json, pathlib, tempfile, sermon_rag as sr; from sermon_rag.ports import ChunkingOptions; prov = sr.SentenceTransformerEmbeddingProvider(batch_size=4); svc = sr.SermonChunkingService(token_counter=prov.make_token_counter()); repo = sr.LanceDbSearchRepository.open_versioned(pathlib.Path(tempfile.gettempdir()) / "tbs-lancedb-demo", index_version="v1"); idx = sr.SermonVideoIndexer(repository=repo, embedding_provider=prov, chunking_service=svc); res = idx.index_extraction_folder(pathlib.Path("tests/fixtures/sermon-rag/extractions/youtube-PrdG01Lc15X"), ChunkingOptions(mode="deterministic_baseline", index_version="v1", target_min_tokens=60, target_max_tokens=140)); search_svc = sr.SermonSearchService(repository=repo, embedding_provider=prov); hyb = search_svc.retrieve("Lucas 15:17-20 o que significa o filho pródigo cair em si?", mode="hybrid_rrf", top_k=5); print(json.dumps({"index_result": res.__dict__, "hybrid_latency_ms": {"embedding": round(hyb.embedding_ms, 2), "search": round(hyb.search_ms, 2), "total": round(hyb.total_ms, 2)}, "hits": [h.to_dict() for h in hyb.hits]}, ensure_ascii=False, indent=2))'
```

## Consultar com síntese verificada (`agy` headless), citações do banco e recusa explícita

```sh
PYTHONPATH=tools/sermon-rag tools/sermon-rag/.venv/bin/python -B -c 'import json, pathlib, tempfile, sermon_rag as sr; from sermon_rag.ports import ChunkingOptions; prov = sr.SentenceTransformerEmbeddingProvider(batch_size=4); svc = sr.SermonChunkingService(token_counter=prov.make_token_counter()); repo = sr.LanceDbSearchRepository.open_versioned(pathlib.Path(tempfile.gettempdir()) / "tbs-lancedb-qa", index_version="v1"); idx = sr.SermonVideoIndexer(repository=repo, embedding_provider=prov, chunking_service=svc); idx.index_extraction_folder(pathlib.Path("tests/fixtures/sermon-rag/extractions/youtube-PrdG01Lc15X"), ChunkingOptions(mode="deterministic_baseline", index_version="v1", target_min_tokens=60, target_max_tokens=140)); qa = sr.SermonQaService(search_service=sr.SermonSearchService(repository=repo, embedding_provider=prov), synthesis_provider=sr.AntigravitySynthesisProvider(), token_counter=prov.make_token_counter()); ans = qa.ask("Segundo Lucas 15:17-20, o que significa o arrependimento bíblico na fala do pregador?", mode="hybrid_rrf", top_k=5); print(json.dumps(ans.to_dict(), ensure_ascii=False, indent=2))'
```

## Bridge NDJSON usada pelo aplicativo desktop Tauri (`sermon_rag.bridge`)

```sh
printf '{"action":"status"}\n' | TBS_RAG_DATA_DIR=/tmp/tbs-rag-demo PYTHONPATH=tools/sermon-rag tools/sermon-rag/.venv/bin/python -B -u -m sermon_rag.bridge
```
