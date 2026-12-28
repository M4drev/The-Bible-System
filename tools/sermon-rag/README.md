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
PYTHONPATH=tools/sermon-rag tools/sermon-rag/.venv/bin/python -B -m unittest discover -s tools/sermon-rag/tests
```
