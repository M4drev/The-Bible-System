# Ingestão de transcrições, original imutável e montador de chunks — T17

> Evidência da tarefa **T17** (`E10`) vinculada ao [PRD de busca local em pregações com RAG](../../planejamento/prds/busca-local-em-pregacoes-com-rag.md) e ao [plano de implementação](../../planejamento/plano.md).

## 1. Módulos entregues no worker isolado (`tools/sermon-rag`)

- **Parser WebVTT estrito, limpeza não destrutiva e pré-agrupamento (`s1..sN`):** [vtt.py](../../../tools/sermon-rag/sermon_rag/vtt.py)
  - Valida cabeçalho `WEBVTT`, ignora blocos `NOTE`/`STYLE`/`REGION` e rejeita timestamps ausentes, malformados, com `end <= start`, fora de ordem cronológica ou com marcas inline fora do intervalo do cue.
  - Remove tags WebVTT antes da decodificação HTML (`unescape`), preservando marcações literais como `&lt;c&gt;`, e desfaz o *roll-up* progressivo de legendas automáticas do YouTube mantendo o vínculo estrito com `source_cue_indices`.
  - Mantém `text_original` intocado como única evidência textual citável, separando `text_clean` (normalização Unicode NFC, espaços, prefixos `>>` e ruídos não-verbais colchetados como `[Música]`/`[Aplausos]`) e descartando cues puramente não-verbais antes de numerar `s1..sN`.
  - Pré-agrupa micro-legendas cortadas até fim de frase + pausa/duração-alvo (`>= 0,4 s` ou `>= 8 s`), aplicando teto de segurança (`<= 18 s` / `<= 45` palavras) para legendas automáticas sem pontuação final.
- **Ingestão verificada de extrações locais (`TranscriptSource`):** [ingestion.py](../../../tools/sermon-rag/sermon_rag/ingestion.py)
  - `LocalExtractionTranscriptSource.load_from_extraction_folder` aceita tanto a pasta direta da revisão (`<run_id>`) quanto a pasta do material (`youtube-<id>`), selecionando deterministicamente a revisão mais recente com transcrição válida.
  - Extrai `video_id` (`source.id`), `video_title` (`source.title`) e `preacher_name` (`source.channel` com fallback para `source.uploader`), prioriza VTT `representation == "source"` e `published` > `automatic` (`pt-BR` > `pt-orig` > `pt`), bloqueia *path traversal* e symlinks, calcula `source_hash` (SHA-256) e confere integridade contra o `sha256` do `manifest.json`.
- **Montador determinístico por IDs, overlap, trava de teto e baseline (`ChunkingService`):** [chunking.py](../../../tools/sermon-rag/sermon_rag/chunking.py)
  - `assemble_chunks_from_boundaries` exige cobertura exata e contígua de `s1..sN` sem lacunas nos núcleos, aplica `hard_token_ceiling` dividindo apenas em fronteiras de segmentos (reservando orçamento para o overlap e proibindo truncamento silencioso), injeta `overlap` à esquerda na faixa de `30–60` tokens por segmentos inteiros e deriva `start_sec`/`end_sec` dos segmentos efetivamente incluídos.
  - Monta `text_search` (`preacher_name | topic | bible_references | context_description text_clean`) e `text_embedding` (`title: ... | text: ...`) sem tocar em `text_original`, executando prova invariante de perda zero via `reconstruct_segments_without_overlap`.
  - `SermonChunkingService` isola `mode="deterministic_baseline"` (apenas para baseline comparativo sem contexto LLM) e falha explicitamente em `mode="llm_contextual"` quando não há provedor `agy` configurado, impedindo fallback silencioso.

## 2. Verificações executadas e limitações desta etapa

- **Suíte Python do worker (`15/15` testes aprovados):** [test_ingestion_and_chunking.py](../../../tools/sermon-rag/tests/test_ingestion_and_chunking.py) e [test_contracts_and_env.py](../../../tools/sermon-rag/tests/test_contracts_and_env.py), confirmando paridade exata campo a campo com a fixture oficial e [contracts_golden.json](../../../tests/fixtures/sermon-rag/contracts_golden.json).
- **Contratos TypeScript, tipagem, lint e build:** `node --test tests/sermon-rag-contracts.test.mjs`, `npm run check` e `npm run build` aprovados sem avisos.
- **Limitações conhecidas (escopo das próximas tarefas):** a obtenção de fronteiras semânticas, `context_description` e `bible_references` via `agy` headless pertence à `T18`; a injeção do tokenizador real e geração de vetores 768D com `google/embeddinggemma-300m` no LanceDB pertence à `T19`; nenhum fluxo visual do aplicativo desktop Tauri foi alterado nesta etapa (integração de UI prevista para `T22`).

## Refino para legendas automáticas `pt-orig` do YouTube em 30/12/2026

Ao indexar gravações reais extraídas pelo downloader (`content.pt-orig.vtt` com *roll-up* de 2 linhas e marcas inline `<HH:MM:SS.mmm><c>`), a gravação `tWiHG3-Xjrk` falhava no cue `3281` com `Timestamp inline '<01:01:37.517>' fora dos limites do cue 3281 (3695400..3697510 ms)` — causada pelo truncamento de `10 ms` que o YouTube aplica antes do cue de transição (`01:01:37.510 --> 01:01:37.520`) sem ajustar a marca inline (`+7 ms`). A auditoria das faixas `pt-orig` também identificou três distorções estruturais na separação e limpeza: (1) pontos finais no meio da linha visual de ~40 colunas eram ignorados por `_ends_complete_sentence`, gerando cortes secos pelo teto de 45 palavras; (2) a linha congelada no topo (*carryover*) esticava `end_sec` sobre a fala da linha seguinte; e (3) tags acústicas do ASR em português como `[risadas]` e `[roncando]` escapavam para `text_clean`.

- **Correção aplicada em [vtt.py](../../../tools/sermon-rag/sermon_rag/vtt.py):**
  - Mantida a validação sintática estrita de `<HH:MM:SS.mmm>`, limitando marcas inline válidas ao intervalo `[start_ms, end_ms]` do cue em vez de abortar o arquivo (alinhado ao WebVTT W3C e a [clips.py](../../../tools/material-extraction/material_extraction/clips.py)).
  - Separados `end_ms` (fim real da fala, avançando apenas em quadros de transição `<= 20 ms`) e `display_end_ms` (janela visual do *carryover* no topo), eliminando sobreposições artificiais entre segmentos vizinhos.
  - Adicionado `_split_units_at_inline_sentence_boundaries`, que divide linhas *rolling* em fins de frase internos (`.!?…`, protegendo abreviações e iniciais) somente quando há timestamp inline real na fonte e fronteira segura de palavra, preservando `text_original` e a prova de perda zero.
  - Ampliado `_NON_VERBAL_TAG_RE` para o vocabulário acústico do ASR do YouTube (`[risadas]`, `[roncando]`, `[palmas]`, `[tosse]`, `[suspiro]`, `[choro]`, `[gritos]`, etc.) e limpeza de `>>` interno em `text_clean`, sem alterar `text_original`.
- **Verificações:** falha reproduzida antes da correção e aprovada depois em [test_ingestion_and_chunking.py](../../../tools/sermon-rag/tests/test_ingestion_and_chunking.py) (`48` testes descobertos no worker, `44/44` offline aprovados), validação sem perda em 3 gravações `pt-orig` reais (`seg_overlaps=0` e redução de cortes no meio de frase de `63%` para `7%` em `dTTRlIIRnjs` e de `36%` para `5%` em `tWiHG3-Xjrk`), `npm run check`, `npm run build`, `18/18` testes Node e automação funcional WebKitGTK [sermon-search-fedora.mjs](../../../tests/sermon-search-fedora.mjs) contra o binário Tauri compilado.
