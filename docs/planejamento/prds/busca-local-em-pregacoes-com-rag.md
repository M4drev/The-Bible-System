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
[Transcrição com timestamps]
       ↓
[Parse + validação + original imutável]
       ↓
[Segmentação inicial determinística por frases/tempo]
       ↓
[LLM via agy: limites semânticos + tags/contexto, em lotes]
       ↓
[Chunker determinístico: 300–500 tokens, overlap 30–60]
       ↓
[Texto original + texto limpo + descrição contextual]
       ↓
[Embedding local (768D) + indexação FTS/BM25 → LanceDB]

[Pergunta]
   ├── BM25 (texto pesquisável)
   └── Embedding local da pergunta → similaridade vetorial
                 ↓
             RRF (fusão)
                 ↓
      Top-k chunks + fontes verificadas
                 ↓
       agy headless (síntese em JSON)
                 ↓
    Validador determinístico de referências
                 ↓
    Resposta com citações OU recusa explícita
```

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

**Escolha operacional:** iniciar com `EmbeddingGemma 300M` se o acesso/licença e a inferência em CPU forem satisfatórios; caso contrário, usar `multilingual-e5-base` e ajustar tamanho efetivo dos chunks ao limite de 512 tokens **incluindo contextualização e tokens especiais**. Aplicar os prompts de consulta/documento exigidos na documentação de cada modelo; normalizar vetores conforme o modelo/métrica. Modelos diferentes **não compartilham o mesmo índice**: criar versões separadas e reindexar.

## 4. Ingestão, chunking e contextualização

**Entrada mínima:** `video_id`, texto/transcrição completa, idioma (se disponível), segmentos ordenados com `start_sec`, `end_sec`, `text`. Aceitar os formatos já presentes na aplicação via adaptador; rejeitar timestamps inválidos/ausentes em vez de fabricá-los.

**Pipeline obrigatório:**

1. Persistir o **texto original imutável** e os segmentos de origem. Criar uma versão de busca com normalização leve (espaços, pontuação evidente e ruídos), sem alterar conteúdo factual.
2. Criar fronteiras candidatas em fim de frase, pausas, troca de tema e segmentos temporizados; preservar a vinculação a IDs de segmentos.
3. Enviar **janelas/lotes** ao Antigravity CLI para sugerir **fronteiras entre segmentos**, categoria/tópicos e uma **descrição contextual curta e factual** por chunk (preferir metadados e trecho vizinho). Não pedir que o LLM reescreva o conteúdo original nem invente detalhes bíblicos.
4. Um chunker **determinístico** aplica os limites abaixo às fronteiras sugeridas pelo LLM. Quando a sugestão for inválida, falhar ou exceder custos, usar divisão determinística por frases/tempo e continuar com contexto mínimo de metadados.
5. Formar `text_search` = contexto factual curto + texto limpo; `text_embedding` = mesmo conteúdo adaptado ao prompt do modelo. Manter `text_original` separado, como **única evidência textual citável**. O contexto gerado é auxílio de recuperação, **não evidência**.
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
  "chunk_id": "video123_0004",
  "segment_ids": ["s25", "s26", "s27"],
  "start_sec": 300.0,
  "end_sec": 338.5,
  "language": "pt",
  "text_original": "Trecho literal derivado da transcrição...",
  "text_clean": "Trecho normalizado para busca...",
  "context_description": "Trecho sobre perdão e reconciliação; tema mencionado nesta pregação.",
  "text_search": "Trecho sobre perdão e reconciliação. Trecho normalizado...",
  "embedding": [0.12, -0.07],
  "embedding_model": "google/embeddinggemma-300m",
  "embedding_dim": 768,
  "index_version": "v1"
}
```

*O vetor acima é abreviado para documentação; o armazenado deve conter exatamente 768 valores finitos.* Guardar também, conforme o repositório, `source_hash`, versão do tokenizer/prompt, status do job e `created_at`.

### Contrato da contextualização via `agy`

**Entrada:** lote com `video_id`, segmentos enumerados e timestamps, janelas vizinhas limitadas e instrução para retornar JSON estruturado. **Saída esperada:** `segment_start_id`, `segment_end_id`, `topic`, `context_description` e, quando aplicável, `boundary_reason`. O serviço valida IDs, ordem, limites e comprimento; descarta campos inventados. Categoria e contexto são metadados de busca, não fonte de verdade. Executar com **timeout, limite de concorrência, retries limitados, cache por hash** e sem ferramentas de execução/escrita desnecessárias. Registrar consumo de tokens da CLI, se informado.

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

## 8. Ordem das tarefas (checklist de implementação)

- [ ] **T01 — Auditoria do repositório:** identificar pontos de integração, stack, dados e testes; preencher as decisões em aberto antes de alterar código.
- [ ] **T02 — Ambiente:** validar Fedora, memória disponível, `agy` autenticado/headless, permissões e saída JSON; criar ambiente isolado e instalar dependências mínimas compatíveis.
- [ ] **T03 — Contratos e fixtures:** definir schemas `TranscriptSegment`, `Chunk`, `SearchHit`, `Citation`, `Answer`; criar transcrições de teste com timestamps verificáveis.
- [ ] **T04 — Ingestão:** implementar parse, normalização não destrutiva, persistência de fonte, validação de tempo, hashing e reindexação incremental.
- [ ] **T05 — Chunking:** implementar segmentação determinística + overlap, mantendo vínculo aos segmentos originais; testar perda zero e timestamps.
- [ ] **T06 — Contextualização LLM:** integrar `agy` em lotes para fronteiras semânticas, temas e contexto curto; JSON Schema, cache, timeout, limites e fallback determinístico.
- [ ] **T07 — Embeddings 768D:** instalar/carregar modelo CPU, respeitar tokenizer/prompts, batch pequeno, sem truncamento silencioso; medir memória e taxa de indexação.
- [ ] **T08 — LanceDB:** salvar registros, vetores e metadados; criar índice FTS e configurar busca vetorial; garantir atualização e exclusão seguras.
- [ ] **T09 — Retrieval híbrido:** implementar BM25 + vetor + RRF; deduplicar overlap e retornar top-k com proveniência. Testar cada rota isoladamente.
- [ ] **T10 — Síntese via `agy`:** limitar contexto, usar esquema JSON e adaptar à interface existente; **sem ferramentas/agentes adicionais**.
- [ ] **T11 — Validação e recusa:** verificar citações contra fontes reais, corrigir/recusar saída inválida e cobrir alucinações em testes.
- [ ] **T12 — Evals e documentação:** medir Recall@k, MRR, qualidade de citações/recusas, CPU/RAM, tempo e tokens; registrar baseline, comandos de execução e próximos experimentos.

**Ordem dos marcos:** primeiro T01–T05 com textos e timestamps corretos; depois T07–T09 para **busca funcional sem LLM**; T06 para melhoria contextual, reindexando; T10–T12 para respostas e testes. O desvio de implementar T06 após a primeira indexação é intencional: permite medir ganhos reais da contextualização.

## 9. Referências técnicas (oficiais)

- [LanceDB Embedded](https://docs.lancedb.com/enterprise/v1-12-0/basics/lancedb-embedded)
- [LanceDB — Hybrid Search / RRF](https://docs.lancedb.com/enterprise/v1-17-0/search/hybrid-search)
- [LanceDB — Full-text Search / BM25](https://docs.lancedb.com/enterprise/v1-17-0/search/full-text-search)
- [Google — EmbeddingGemma 300M](https://huggingface.co/google/embeddinggemma-300m)
- [Multilingual E5 Base](https://huggingface.co/intfloat/multilingual-e5-base)
- [Antigravity CLI — Headless Mode](https://antigravity.google/docs/cli/headless/)
- [Antigravity CLI — Reference](https://antigravity.google/docs/cli/reference/)

**Instrução final à IA implementadora:** este PRD especifica comportamento, não a estrutura final de arquivos nem a linguagem da aplicação. Antes de escolher bibliotecas/adaptadores e alterar o código, examine o repositório existente, destaque incompatibilidades e implemente incrementalmente com testes.
