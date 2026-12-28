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

```sh
PYTHONPATH=tools/sermon-rag tools/sermon-rag/.venv/bin/python -B -m unittest discover -v -s tools/sermon-rag/tests
```

## Inspecionar ingestão e chunking baseline manualmente

```sh
PYTHONPATH=tools/sermon-rag tools/sermon-rag/.venv/bin/python -B -c 'import json, pathlib, sermon_rag as sr; doc = sr.LocalExtractionTranscriptSource().load_from_extraction_folder(pathlib.Path("tests/fixtures/sermon-rag/extractions/youtube-PrdG01Lc15X")); print(json.dumps({"video_id": doc.video_id, "video_title": doc.video_title, "preacher_name": doc.preacher_name, "segments": [s.to_dict() for s in doc.segments]}, ensure_ascii=False, indent=2))'
```
