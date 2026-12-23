# PRD — RAG Local-First para Busca em Pregações

**Status:** MVP para implementação  
**Data:** 22/12/2026  
**Prioridades:** fidelidade das citações > qualidade da recuperação > latência > economia de recursos/tokens  
**Integração:** módulo a incorporar numa aplicação **já existente**. A IA implementadora deverá inspecionar o repositório, identificar stack, contratos, rotas, persistência, testes e padrões atuais, e preencher as decisões de integração **sem reestruturar desnecessariamente o aplicativo**.

## 1. Objetivo e escopo

Pesquisar transcrições de pregações/podcasts (português e outros idiomas) por **palavras e significado**, respondendo apenas com evidências existentes no acervo e citações verificáveis de `video_id`, `start_sec` e `end_sec`. Preparar a arquitetura para comparação posterior de modelos e adição do Codex CLI.

**MVP inclui:** ingestão de transcrições temporizadas; normalização não destrutiva; chunking semântico assistido por LLM com overlap; descrição contextual por chunk; embeddings **locais de 768 dimensões**; LanceDB embutido; BM25 + busca vetorial + RRF; síntese via **Antigravity CLI (`agy`)**; validação de citações; recusa fundamentada; testes e métricas.

**Fora do MVP:** reranker neural, agentes autônomos de pesquisa em loops, Parent-Child RAG, Adaptive RAG, serviços vetoriais em nuvem, transcrição de áudio, fine-tuning, Codex CLI em produção, LLM gerador local. Preparar interfaces para inclusão futura, sem implementar prematuramente.

## 2. Arquitetura

```text
[1. Transcrição com timestamps (.vtt) + manifest.json]
       ↓
[2. Parse + validação + original imutável + metadados do canal]
       ↓
[3. Pré-agrupamento de micro-legendas em frases numeradas (s1..sN)]
       ↓
[4. LLM via agy (em lotes): limites semânticos + contexto + versículos (JSON)]
       ↓
[5. Montador determinístico: união por IDs + overlap (30–60) + trava de teto]
       ↓
[6. Separação de campos: original citável vs. texto de busca vs. prompt de embedding]
       ↓
[7. Embedding local (EmbeddingGemma 300M → vetor 768D) + FTS/BM25 → LanceDB]

[8. Pergunta do usuário]
   ├── [9a. Busca léxica BM25 (palavras, nomes, pregador, versículos)]
   └── [9b. Embedding local da pergunta → busca por similaridade vetorial]
                 ↓
            [10. RRF (fusão de rankings) + deduplicação → Top-k chunks]
                 ↓
       [11. agy headless (síntese estrita em JSON sobre text_original)]
                 ↓
    [12. Validador determinístico de referências e timestamps]
                 ↓
    [13. Resposta com citações verificadas OU recusa explícita]
```

### Papel de cada etapa

1. **Transcrição com timestamps (`.vtt`) + `manifest.json`:** entrada bruta gerada pelo módulo de download do app. Fornece os arquivos `.vtt` temporizados e lê automaticamente do `manifest.json` o `video_id`, `video_title` e `preacher_name` (nome do canal/publicador no YouTube), sem depender do LLM para descobrir autor ou título.
2. **Parse + validação + original imutável + metadados do canal:** converte o `.vtt` bruto (picotado em blocos de 2–4s) em segmentos ordenados com `start_sec`, `end_sec` e `text`, rejeita timestamps inválidos e calcula `source_hash` para indexação incremental. Salva `text_original` intocado separado de `text_clean` (limpeza leve de ruídos/espaços) para garantir fidelidade absoluta nas citações.
3. **Pré-agrupamento de micro-legendas em frases numeradas (`s1`..`sN`):** não é o chunking final. Apenas une legendas cortadas no meio da frase em unidades candidatas numeradas mantendo os timestamps presos aos IDs. Serve como uma "régua numerada" para o LLM apontar onde cortar sem precisar reescrever a transcrição (evitando perda de timestamps, alto custo de tokens de saída e alteração da fala — padrão *LumberChunker*).
4. **LLM via `agy` em lotes (limites semânticos + contexto + versículos em JSON):** etapa organizacional de texto (**o `agy` não gera vetores nem coordenadas matemáticas**). Recebe lotes deslizantes de segmentos numerados + título/pregador e devolve um JSON indicando onde começa e termina cada subtópico/argumento (`segment_start_id`, `segment_end_id`), o `topic`, uma `context_description` curta (*Contextual Retrieval*, ~30–60 tokens resolvendo sujeitos e referências implícitas) e `bible_references` (versículos citados explicitamente ou explicados tematicamente, já normalizados para integração futura com o leitor bíblico do app).
5. **Montador determinístico (união por IDs + overlap 30–60 + trava de teto):** executa o trabalho mecânico sobre os cortes escolhidos pelo LLM — junta os segmentos reais `sX..sY`, calcula `start_sec` e `end_sec` exatos, verifica que nenhum segmento ficou de fora, injeta o `overlap` de 30–60 tokens nas bordas e valida o teto físico da janela do modelo (dividindo em fim de frase apenas na anomalia de um bloco exceder o limite seguro). Se o `agy` falhar após os *retries*, a indexação do vídeo pausa com erro explícito (aproveitando cache dos lotes já concluídos), sem fallback silencioso que poluiria o índice com chunks sem contexto.
6. **Separação de campos (original citável vs. busca vs. embedding):** mantém `text_original` puro para exibição/citação e monta duas visões enriquecidas: `text_search` (concatenando `preacher_name`, `topic`, `bible_references` legíveis, `context_description` e `text_clean` para dar match determinístico exato no BM25 sem listas abertas de keywords genéricas) e `text_embedding` (formatado com o prefixo oficial `title: ... | text: ...` do `EmbeddingGemma 300M`, mantendo a descrição contextual curta para não diluir a fala do pregador).
7. **Embedding local (`EmbeddingGemma 300M` → vetor 768D) + indexação FTS/BM25 → LanceDB:** **é aqui que nasce o vetor matemático**. O modelo local `google/embeddinggemma-300m` (janela de 2.048 tokens) roda na CPU em pequenos lotes e converte cada `text_embedding` em 768 coordenadas numéricas normalizadas (`float32`). Em seguida, o LanceDB embutido grava localmente os metadados (incluindo `preacher_name` e `bible_references`), a coluna vetorial 768D e o índice invertido FTS/BM25 em português (*stemming* + *ASCII folding*).
8. **Pergunta do usuário:** entrada em linguagem natural (ex.: termo exato, dúvida conceitual, referência bíblica ou menção a um pregador/canal).
9. **Busca paralela — (9a) BM25 léxico + (9b) Similaridade vetorial:** simultaneamente, o índice BM25 busca correspondência determinística de palavras/versículos/pregador em `text_search`, enquanto o `EmbeddingGemma 300M` converte a pergunta localmente em um vetor 768D (`task: search result | query: ...`) para buscar chunks de significado próximo por similaridade de cosseno.
10. **RRF (fusão de rankings) + deduplicação → Top-k chunks:** como a pontuação do BM25 e a similaridade vetorial usam escalas matemáticas incompatíveis, o **RRF** (*Reciprocal Rank Fusion*) funde as duas listas pela posição no ranking, deduplica trechos vizinhos repetidos pelo overlap e seleciona os melhores 5–8 chunks verificados.
11. **`agy` headless (síntese estrita em JSON):** recebe a pergunta e somente os `text_original` dos top-k chunks (com seus `chunk_id`, `video_id` e tempos), gerando resposta estruturada em JSON estrito presa exclusivamente às evidências enviadas.
12. **Validador determinístico de referências e timestamps:** código local inspeciona o JSON do `agy`, confere se todos os `chunk_id` citados pertencem de fato ao lote enviado, substitui `start_sec` e `end_sec` pelos valores canônicos do banco (ignorando tempos digitados pelo LLM) e rejeita citações órfãs ou JSON malformado (com até 1 tentativa controlada de correção sem nova busca).
13. **Resposta com citações verificadas OU recusa explícita:** entrega final ao usuário contendo a síntese acompanhada dos links clicáveis de vídeo/tempo (`video_id`, `start_sec`, `end_sec`) comprovados no acervo — ou a mensagem explícita `"Não encontrei informação suficiente no acervo para responder com segurança."` quando não houver suporte factual ou a validação falhar.

**Restrições arquiteturais:** pipeline direto e modular, sem LangChain/LlamaIndex no MVP; **sem modelo neural de reranking**. RRF é fusão matemática de rankings, não reranking neural. A síntese não deve disparar buscas adicionais nem loops agênticos.

## 3. Ambiente e dependências

- **Máquina-alvo:** Fedora 44, Intel i7-1255U (CPU/AVX2), ~15 GiB de RAM total; manter folga para sistema/IDE, evitar swap e paralelismo desnecessário.
- **Banco:** LanceDB Embedded (diretório persistente local), com índice FTS/BM25 e vetores de dimensão fixa; sem Docker ou servidor obrigatório.
- **Embeddings:** biblioteca `sentence-transformers`, backend PyTorch/CPU, ou implementação equivalente que se integre à stack encontrada. **Não impor Python ao restante da aplicação**; isolar a inferência em adaptador/worker quando necessário.
- **CLI geradora:** Antigravity CLI `agy`, autenticada pelo usuário. Verificar `agy --version`/`agy --help`; modo headless: `agy -p ... --output-format json --json-schema <arquivo>`. Consumir `structured_output` e verificar `status`, saída e erros. Validar o comportamento real em subprocesso **sem TTY** antes de depender dele.
- **Codex CLI:** apenas contrato futuro `SynthesisProvider`; não instalar nem integrar no MVP.
- **Instalação de referência**, *somente se o worker escolhido usar Python*:

```bash
sudo dnf install -y python3 python3-pip
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -U pip
python -m pip install lancedb sentence-transformers torch
agy --version
agy --help
```

Versionar dependências no gerenciador já existente, travar versões após smoke tests e **não** instalar pacotes de desenvolvimento desnecessários globalmente. A IA implementadora deve confirmar os comandos/API da versão instalada, principalmente criação do índice FTS e busca híbrida.

### Embeddings — modelos candidatos (768D)

| Modelo | Papel | Limite de entrada | Observações |
|---|---|---|---|
| `google/embeddinggemma-300m` | **Candidato inicial** | 2.048 tokens | 768D; multilíngue; permite dimensões menores em testes futuros; **licença/termos Gemma exigem aceite**. |
| `intfloat/multilingual-e5-base` | Baseline comparativo / alternativa | 512 tokens | 768D; MIT; exige prefixos `query: ` e `passage: `; não permitir truncamento silencioso. |

**Escolha operacional:** priorizar `google/embeddinggemma-300m` (janela ampla de 2.048 tokens, ideal para acomodar chunks lógicos completos + contextualização sem truncamento silencioso), validando aceite de licença e latência em CPU; manter `multilingual-e5-base` apenas como baseline comparativo/contingência (ajustando o teto efetivo para 512 tokens caso utilizado). Aplicar os prompts oficiais de consulta/documento exigidos por cada modelo (ex.: `task: search result | query: ...` e `title: ... | text: ...` no EmbeddingGemma); normalizar vetores conforme o modelo/métrica. Modelos diferentes **não compartilham o mesmo índice**: criar versões separadas e reindexar.

## 4. Ingestão, chunking e contextualização

**Entrada mínima:** `video_id`, `video_title` e `preacher_name` (obtido automaticamente do campo de canal/publicador no `manifest.json` da extração local), texto/transcrição completa, idioma (se disponível) e segmentos ordenados com `start_sec`, `end_sec`, `text`. Aceitar os formatos já presentes na aplicação via adaptador; rejeitar timestamps inválidos/ausentes em vez de fabricá-los.

**Pipeline obrigatório:**

1. Persistir o **texto original imutável**, os metadados do manifesto (`preacher_name`, `video_title`) e os segmentos de origem. Criar uma versão de busca com normalização leve (espaços, pontuação evidente e ruídos), sem alterar conteúdo factual.
2. Pré-agrupar micro-legendas quebradas em unidades candidatas numeradas (fim de frase/pausas), preservando a vinculação estrita aos IDs e timestamps dos segmentos.
3. Enviar **janelas/lotes** ao Antigravity CLI instruindo o prompt a separar **subtópicos ou argumentos autocontidos** já visando a faixa-alvo de tokens, retornando em JSON **fronteiras entre segmentos** (`segment_start_id`, `segment_end_id`), `topic`, uma **descrição contextual curta e factual** (~30–60 tokens) e `bible_references` (versículos citados ou explicados no trecho, quando houver). Não pedir que o LLM reescreva o conteúdo original, não gerar listas abertas de keywords genéricas e não inventar referências bíblicas.
4. Um **montador determinístico** une os segmentos `sX..sY` definidos pelo LLM, verifica cobertura sem lacunas, aplica o `overlap` (30–60 tokens) e impõe apenas uma trava de segurança caso algum bloco exceda o teto físico de tokens. Se a chamada ao `agy` falhar ou retornar estrutura inválida após os *retries*, interromper a indexação do vídeo com erro explícito (preservando cache dos lotes válidos já processados), **sem fallback silencioso** para não misturar chunks sem contexto no índice.
5. Formar `text_search` = `preacher_name` + `topic` + `bible_references` legíveis + `context_description` + `text_clean` (garantindo match determinístico no BM25 para nomes, canal e versículos); formar `text_embedding` = contexto curto + `text_clean` adaptado ao prompt oficial do modelo (`title: ... | text: ...`). Manter `text_original` separado, como **única evidência textual citável**. O contexto gerado é auxílio de recuperação, **não evidência**.
6. Gerar **um vetor por chunk**, armazenar tudo no LanceDB e construir/atualizar índice FTS. Evitar duplicatas no resultado quando o overlap faz chunks vizinhos conterem as mesmas frases.

| Parâmetro | Configuração inicial |
|---|---|
| Tamanho-alvo | **300–500 tokens** por chunk, com verificação no tokenizador do modelo |
| Overlap | **30–60 tokens**, quando necessário, preferindo frases inteiras |
| Quebra | Fim de frase/assunto; nunca cortar arbitrariamente no meio da ideia se evitável |
| Timestamp | `start_sec` / `end_sec` derivados dos **segmentos originais efetivamente incluídos** (incluindo overlap) |
| Identificador | `video_id` + `chunk_id` estável e determinístico |
| Retenção | Original, texto limpo, contexto gerado, IDs dos segmentos e vetor |

**Regra de precisão:** se os tempos da fonte forem por legenda/segmento, não apresentar precisão de palavra que não existe. O overlap **não remove palavras** nem altera a transcrição canônica; apenas repete parte do texto nos chunks indexados. Validar reconstrução integral e ordenada dos segmentos **sem overlap** para provar ausência de perda. Alteração de modelo, prompt, divisão ou normalização gera nova `index_version` e reindexação reproduzível.

### Contrato mínimo do registro

```json
{
  "video_id": "video123",
  "video_title": "O Filho Pródigo e a Graça",
  "preacher_name": "Nome do Canal no Manifesto",
  "chunk_id": "video123_0004",
  "segment_ids": ["s25", "s26", "s27"],
  "start_sec": 300.0,
  "end_sec": 338.5,
  "language": "pt-BR",
  "topic": "Arrependimento e retorno ao Pai",
  "bible_references": [
    {
      "book_id": "LUK",
      "chapter": 15,
      "verse_start": 17,
      "verse_end": 20,
      "label": "Lucas 15:17-20",
      "mention_type": "explicit"
    }
  ],
  "text_original": "Trecho literal derivado da transcrição...",
  "text_clean": "Trecho normalizado para busca...",
  "context_description": "Exposição sobre o momento em que o filho pródigo cai em si em Lucas 15.",
  "text_search": "Nome do Canal no Manifesto | Arrependimento e retorno ao Pai | Lucas 15:17-20 | Exposição sobre o momento em que o filho pródigo cai em si em Lucas 15. Trecho normalizado...",
  "embedding": [0.12, -0.07],
  "embedding_model": "google/embeddinggemma-300m",
  "embedding_dim": 768,
  "index_version": "v1"
}
```

*O vetor acima é abreviado para documentação; o armazenado deve conter exatamente 768 valores finitos.* Guardar também, conforme o repositório, `source_hash`, versão do tokenizer/prompt, status do job e `created_at`. O campo `preacher_name` é preenchido deterministicamente a partir do canal/publicador registrado no `manifest.json` do download. Os itens de `bible_references` usam `book_id` no padrão USFM de 3 letras já adotado pelo leitor BLIVRE do aplicativo (`GEN`, `PSA`, `MAT`, `LUK`, `JHN`, `ROM` etc.) e distinguem `mention_type` entre `"explicit"` (citado/lido diretamente) e `"thematic"` (ensino claramente ligado à passagem), preparando integração futura onde a leitura de um capítulo/versículo na Bíblia lista pregações e trechos temporizados relacionados.

### Contrato da contextualização via `agy`

**Entrada:** lote com `video_id`, `video_title`, `preacher_name`, segmentos enumerados com timestamps, janela vizinha limitada e instrução para retornar JSON estruturado. **Saída esperada por chunk:** `segment_start_id`, `segment_end_id`, `topic`, `context_description` (~30–60 tokens), `bible_references` (lista vazia `[]` quando não houver referência clara) e, quando aplicável, `boundary_reason`. O serviço valida IDs, ordem, continuidade sem lacunas, comprimento e existência real de livro/capítulo/versículo no cânon bíblico (descartando referências inexistentes ou campos inventados). Categoria, versículos extraídos e contexto são metadados de busca/navegação, não evidência textual citável. Executar com **timeout, limite de concorrência, retries limitados, cache por hash de lote** e sem ferramentas de execução/escrita desnecessárias. Registrar consumo de tokens da CLI, se informado.

## 5. Consulta, síntese e citações

1. Embedding **local** da pergunta, com prompt correto do modelo.
2. Recuperar candidatos via **BM25/FTS** e **similaridade vetorial** (ex.: top 20 de cada rota, configurável).
3. Fundir por **RRF** e selecionar inicialmente **top 5–8 chunks**, deduplicando trechos sobrepostos; incluir `video_id`, `chunk_id`, `start_sec`, `end_sec` e `text_original` no contexto enviado ao LLM. Monitorar o limite de tokens e cortar apenas em limites completos de evidência.
4. Invocar `agy` em modo headless com **schema JSON** para `{ "status": "answered|insufficient_evidence", "answer": "...", "citations": [{ "chunk_id": "...", "video_id": "...", "start_sec": 0, "end_sec": 0 }] }`.
5. Instruir: usar **somente** os textos originais recuperados; não misturar conhecimento externo ou contexto gerado; não inventar citações; responder **"Não encontrei informação suficiente no acervo para responder com segurança."** quando a evidência não sustentar a resposta.
6. **Validação pós-LLM determinística:** todos os `chunk_id` citados devem existir no resultado efetivamente enviado, corresponder a `video_id` e aos limites de tempo reais; devolver timestamps **do banco** (não confiar em valores inventados pelo modelo); rejeitar citações órfãs, respostas sem suporte identificável ou saída JSON inválida. A validação de IDs/tempos **não garante** que cada afirmação esteja semanticamente sustentada: cobrir isso com testes e revisão.
7. Se falhar: uma tentativa controlada de correção **sem novas buscas**; persistindo a falha, recusar explicitamente. Não afirmar resposta confiável sem citação válida.

**Privacidade:** embeddings e banco são locais, mas **os trechos enviados ao Antigravity CLI podem ser processados remotamente**. Verificar autenticação, cotas e termos de uso antes de indexações em lote e antes de expor como produto a terceiros. O fato de dispensar API paga de LLM não implica execução totalmente offline nem uso ilimitado.

## 6. Integração à aplicação existente — a preencher pela IA implementadora

Antes de codificar, inspecionar repositório e registrar: stack/backend; origem e formato das transcrições; esquema de vídeos; módulos e pastas; autenticação/autorização; UI/API da busca; logger; jobs/background; testes; gerenciador de dependências. **Reaproveitar o existente.** Não inventar novas rotas, tabelas ou UI sem verificar as atuais.

Interfaces lógicas a implementar sem vincular a linguagem:

- `TranscriptSource` → lê vídeo e segmentos temporizados.
- `ChunkingService` → fronteiras LLM + limites determinísticos + overlap.
- `EmbeddingProvider` → `embedDocuments` / `embedQuery`, modelo e dimensão configuráveis.
- `SearchRepository` → LanceDB, FTS, vetores, fusão RRF.
- `SynthesisProvider` → `AntigravityProvider` agora; `CodexProvider` depois.
- `CitationValidator` → resolve e valida fontes.
- `EvaluationRunner` → benchmarks repetíveis, latência e qualidade.

A integração deve preservar os comportamentos existentes, funcionar sem GPU e permitir indexação incremental **idempotente** (hash do conteúdo, upsert/reprocessamento e remoção de chunks obsoletos quando o vídeo mudar).

## 7. Testes e observabilidade — obrigatórios no MVP

Construir conjunto versionado inicial de **30–50 perguntas** em português (e algumas multilíngues), com `video_id` e intervalos corretos anotados manualmente. Incluir buscas literais, paráfrases, temas implícitos, erros de legenda, trechos próximos, vídeos conflitantes e **perguntas sem resposta no acervo**.

**Executar comparativos reproduzíveis:** (A) BM25, (B) vetor 768D, (C) BM25+vetor+RRF, (D) com/sem descrição contextual. Comparar depois modelos `EmbeddingGemma 300M` e `multilingual-e5-base` em **índices independentes**.

| Métrica | O que demonstra |
|---|---|
| Recall@5 / Recall@10 | Se o trecho de referência foi recuperado |
| MRR@10 | Se a evidência aparece cedo no ranking |
| Precisão de citação | Proporção de citações que apontam para trecho correto |
| Taxa de recusa correta | Ausência de resposta quando não há evidências |
| Latência p50/p95 | Separada em embedding, busca, CLI e total |
| Tokens/consulta e tokens/indexação | Custo e eficiência da contextualização/síntese |
| RAM pico, tamanho do índice, chunks/s | Adequação ao i7/15 GiB |

**Critérios de aceite:** sem perda de segmentos; vetores todos com 768D; busca híbrida funcional; citações e timestamps resolvidos pelo banco; nenhuma citação inexistente exibida; recusa explícita nos casos sem evidência; indexação incremental reproduzível; relatório de benchmark salvo. Definir metas quantitativas de qualidade/latência **após o baseline medido**; não presumir números para essa CPU.

## 8. Épicos, tarefas e marcos de execução

O checklist único de acompanhamento (`[ ]` / `[x]`) reside em [plano.md](../plano.md), preservando a numeração histórica do repositório nos épicos **`E10`–`E12`** (`T16`–`T23`):

- **E10 — Base, ingestão e chunking semântico de pregações**
  - **T16 — Auditoria de integração, ambiente local e contratos do RAG:** inspecionar repositório, validar `agy` headless sem TTY + JSON Schema no Fedora 44, preparar ambiente isolado com dependências mínimas e definir contratos/fixtures temporizadas verificáveis.
  - **T17 — Ingestão de transcrições, original imutável e montador de chunks:** parse de `.vtt` + `manifest.json` (`preacher_name`, `video_title`), validação de tempo, `source_hash`, pré-agrupamento numerado (`s1..sN`) e montador por IDs com overlap, trava de teto e perda zero (incluindo modo determinístico isolado apenas para baseline de benchmark).
  - **T18 — Chunking semântico, contextualização e referências bíblicas via `agy`:** integração do `agy` em lotes para fronteiras lógicas, `topic`, `context_description` e `bible_references` (USFM validado contra o cânon BLIVRE), com JSON Schema, cache por lote, timeout, retries e falha explícita retomável sem poluir o índice.
- **E11 — Indexação híbrida local e recuperação em pregações**
  - **T19 — Embeddings locais 768D (`EmbeddingGemma 300M`) e persistência no LanceDB:** inferência local em CPU com prompts oficiais e lotes pequenos sem truncamento silencioso; gravação de vetores, metadados e índice FTS/BM25 em português no LanceDB com atualização/exclusão atômica por `video_id`.
  - **T20 — Recuperação híbrida (BM25 + vetor + RRF) e deduplicação:** busca paralela, fusão RRF, deduplicação de overlap e retorno dos top-k chunks com proveniência completa, testando cada rota isoladamente e combinada.
- **E12 — Síntese verificada, interface de busca e avaliação do RAG**
  - **T21 — Síntese via `agy` headless, validador determinístico de citações e recusa:** síntese em JSON estrito somente sobre `text_original`, sem ferramentas extras; validação determinística de `chunk_id`/tempos contra o banco, 1 tentativa controlada de correção e recusa explícita.
  - **T22 — Integração da busca e indexação ao aplicativo desktop:** indexação sob demanda/cancelável e consulta integrada ao aplicativo Tauri no Fedora, com abertura do trecho citado e automação funcional WebKitGTK.
  - **T23 — Conjunto de avaliação, benchmarks comparativos e documentação do fluxo:** dataset de 30–50 perguntas anotadas, avaliação de Recall@k, MRR@10, precisão de citação, recusa, latência, CPU/RAM e tokens nos cenários A–D, com relatório de baseline e guia do fluxo.

**Ordem recomendada dos marcos:** primeiro `T16`–`T17` com textos e timestamps verificados; depois `T19`–`T20` sobre o baseline determinístico para validar a **busca híbrida funcional sem LLM**; em seguida `T18` reindexando com cortes semânticos, contexto e versículos (permitindo medir o ganho real da contextualização); por fim `T21`–`T23` para síntese, integração desktop e benchmarks completos.

## 9. Referências técnicas (oficiais)

- [LanceDB Embedded](https://docs.lancedb.com/enterprise/v1-12-0/basics/lancedb-embedded)
- [LanceDB — Hybrid Search / RRF](https://docs.lancedb.com/enterprise/v1-17-0/search/hybrid-search)
- [LanceDB — Full-text Search / BM25](https://docs.lancedb.com/enterprise/v1-17-0/search/full-text-search)
- [Google — EmbeddingGemma 300M](https://huggingface.co/google/embeddinggemma-300m)
- [Multilingual E5 Base](https://huggingface.co/intfloat/multilingual-e5-base)
- [Antigravity CLI — Headless Mode](https://antigravity.google/docs/cli/headless/)
- [Antigravity CLI — Reference](https://antigravity.google/docs/cli/reference/)

**Instrução final à IA implementadora:** este PRD especifica comportamento, não a estrutura final de arquivos nem a linguagem da aplicação. Antes de escolher bibliotecas/adaptadores e alterar o código, examine o repositório existente, destaque incompatibilidades e implemente incrementalmente com testes.
