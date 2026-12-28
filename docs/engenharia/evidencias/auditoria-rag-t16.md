# Auditoria de integração, ambiente local e contratos do RAG — T16

> Evidência da tarefa **T16** (`E10`) vinculada ao [PRD de busca local em pregações com RAG](../../planejamento/prds/busca-local-em-pregacoes-com-rag.md) e ao [plano de implementação](../../planejamento/plano.md).

## 1. Pontos de integração inspecionados no repositório (Seção 6 do PRD)

| Dimensão | Estado atual encontrado | Decisão de integração para `E10`–`E12` |
| --- | --- | --- |
| **Stack e backend** | Tauri 2 (`src-tauri/`), React 19 + TypeScript 5.9 estrito + Vite 8 (`src/`), Node `>=24.22.1 <25`. | Seguir `UI → contrato de aplicação → adaptador`, mantendo regras e tipos puros em `src/features/sermon-search/` sem dependências de plataforma. |
| **Origem das transcrições e esquema de vídeos** | `tools/material-extraction/material_extraction/storage.py` grava revisões em `<destino>/youtube-<id>/extractions/<run_id>/` contendo `manifest.json` (`schema_version: 1`) e arquivos `.vtt` brutos (`kind: "transcript"`, `representation: "source"`). | Ler `video_id` de `source.id`, `video_title` de `source.title` e `preacher_name` deterministicamente de `source.channel` (com fallback para `source.uploader`). Priorizar faixa `published` sobre `automatic` quando ambas existirem e rejeitar timestamps ausentes/inválidos. |
| **Cânon bíblico e USFM** | O pacote `content/packages/blivre/` define 73 códigos USFM de 3 letras nos perfis `protestant` (66) e `catholic` (73) em `canon-profiles.json`, com cobertura por capítulo/versículos em `manifest.json` e `records.jsonl`. | `BibleReference.book_id` restringe-se exatamente aos 73 códigos USFM da BLIVRE, preparando vínculo futuro entre capítulos lidos na Bíblia e trechos temporizados de pregações. |
| **Módulos históricos a preservar sem acoplamento** | `src/features/materials/`, `src/infrastructure/sqlite/TauriMaterialRepository.ts`, `src-tauri/src/materials.rs` (`#[cfg(test)]`) e `tools/transcript-categorization/` pertencem ao piloto retirado em 30/11/2026. | Não acoplar o RAG aos módulos legados. Os novos contratos residem em `src/features/sermon-search/` e o worker isolado em `tools/sermon-rag/`. |
| **Comunicação nativa e jobs canceláveis** | `src-tauri/src/extraction.rs` e `src-tauri/src/clips.rs` invocam Python diretamente sem shell (`Command::new`), comunicando NDJSON/JSON via `stdin`/`stdout` e `tauri::ipc::Channel`, com cancelamento por evento/`stdin` fechado. | Reutilizar o mesmo protocolo de subprocesso isolado sem shell na integração desktop da `T22`, configurável por variável de ambiente (ex.: `TBS_RAG_PYTHON` apontando para `tools/sermon-rag/.venv/bin/python` em desenvolvimento) sem impor PyTorch/LanceDB ao extrator leve. |
| **Persistência local** | `library.sqlite3` em `app_local_data_dir()` armazena o leitor BLIVRE e preferências versionadas por migrações SQL. | Manter o índice LanceDB em diretório dedicado por `index_version` nos dados locais do app (ex.: `app_local_data_dir()/sermon-rag/<index_version>.lancedb`), preservando `library.sqlite3` intacto. |
| **UI e reprodução temporizada** | `StudyWorkspace` (`src/features/workspace/domain/workspace.ts`) organiza painéis e abas (`bible`, `materials`, `extraction`); `ClipStudio` (`src/features/clips/`) reproduz mídia local com VTT. | Não alterar a UI antes da `T22`. Na `T22`, conectar citações verificadas (`video_id`, `start_sec`, `end_sec`) à abertura do trecho temporizado no fluxo local seguindo `DESIGN.md`. |

## 2. Validação real do `agy` headless sem TTY no Fedora 44

Testado em 28/12/2026 com `agy 1.6.4` (`/home/matheus/.local/bin/agy`) invocado via `subprocess.run` em Python com `stdin=subprocess.DEVNULL` e `start_new_session=True` (sem `/dev/tty`), flags `-p`, `--output-format json`, `--json-schema`, `--disable-slash-commands`, `--mode plan` e `--print-timeout 60s`:

- **Saída verificada (`returncode == 0`):** retorna objeto JSON único em `stdout` com as chaves `conversation_id`, `status`, `response`, `duration_seconds`, `num_turns`, `structured_output`, `json_schema` e `usage`.
- **Critério de sucesso determinístico:** `status == "SUCCESS"` (maiúsculo) e `structured_output` já desserializado em conformidade com o arquivo passado a `--json-schema`.
- **Telemetria nativa de tokens:** o campo `usage` informa `input_tokens`, `output_tokens`, `thinking_tokens`, `cache_read_tokens` e `total_tokens`, atendendo diretamente às métricas de custo da Seção 7 do PRD.
- **Comportamento de erro sem TTY:** schema ausente/inválido ou timeout encerra imediatamente com `returncode != 0` e mensagem diagnóstica em `stderr`, sem bloquear aguardando terminal interativo. O wrapper `tools/sermon-rag/sermon_rag/agy_client.py` encapsula comando, timeout e validação pós-execução contra `jsonschema` (`Draft202012Validator`).

## 3. Ambiente Python isolado e travado (`tools/sermon-rag`)

Validado no Fedora 44 (`Python 3.14.10`, CPU x86_64 sem CUDA) em `tools/sermon-rag/.venv`, instalado exclusivamente com wheels binários (`--only-binary=:all:` e índice CPU oficial do PyTorch):

- `torch==2.16.0+cpu` (`torch.cuda.is_available() == False`)
- `lancedb==0.42.1` + `pyarrow==27.0.0` + `numpy==2.5.5`
- `sentence-transformers==6.3.0` + `transformers==5.27.1` + `tokenizers==0.23.3`
- `jsonschema==4.26.0`

**API do LanceDB `0.42.1` confirmada em smoke test:**
- `table.create_fts_index(...)` está marcada como *deprecated* desde a `0.25.0`; a API canônica sem avisos é `from lancedb.index import FTS` com `table.create_index("text_search", config=FTS(language="Portuguese", stem=True, ascii_folding=True), replace=True)`.
- O índice FTS nativo resolveu flexões e acentuação em português (ex.: consulta `"prodigo arrependimentos"` recuperando `"pródigo"` e `"arrependimento"`) sem exigir `tantivy` externo.
- A busca híbrida nativa opera com `table.search(query_type="hybrid", vector_column_name="embedding", fts_columns="text_search").vector(...).text(...).rerank(RRFReranker())`.

## 4. Contratos, Schemas e Fixtures entregues

- **TypeScript:** [contracts.ts](../../../src/features/sermon-search/domain/contracts.ts) e [SermonRagPorts.ts](../../../src/features/sermon-search/application/ports/SermonRagPorts.ts) (`TranscriptSegment`, `TranscriptDocument`, `BibleReference`, `ChunkDraft`, `Chunk`, `SearchHit`, `Citation`, `Answer` e interfaces `TranscriptSource`, `ChunkingService`, `EmbeddingProvider`, `SearchRepository`, `SynthesisProvider`, `CitationValidator`, `EvaluationRunner`).
- **Python e JSON Schemas:** [contracts.py](../../../tools/sermon-rag/sermon_rag/contracts.py), [ports.py](../../../tools/sermon-rag/sermon_rag/ports.py), [agy_client.py](../../../tools/sermon-rag/sermon_rag/agy_client.py), [chunking_schema.json](../../../tools/sermon-rag/sermon_rag/schemas/chunking_schema.json) e [synthesis_schema.json](../../../tools/sermon-rag/sermon_rag/schemas/synthesis_schema.json).
- **Fixtures temporizadas verificáveis:** `tests/fixtures/sermon-rag/` com extração sintética no layout do downloader (`manifest.json` + `content.pt-BR.vtt` com SHA-256 verificado) e gabarito compartilhado `contracts_golden.json` (casos válidos e inválidos exercitados tanto em Node quanto em Python).
