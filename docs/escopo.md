# Escopo do produto

O The Bible System serve para acompanhar palestras bíblicas e consultar a Bíblia no PC.

## Em uso

| Fluxo | Comportamento disponível |
| --- | --- |
| [Baixar mídia](guias/baixar-midia.md) | Consultar vídeos ou playlists do YouTube, escolher itens, qualidade e pasta. Baixar vídeo ou somente áudio com as faixas VTT brasileiras disponíveis, distinguindo publicadas e automáticas. |
| [Materiais](guias/player-e-cortes.md) | Abrir a pasta de uma gravação, reproduzir vídeo ou áudio local, acompanhar legendas e exportar o intervalo marcado como MP4 vertical legendado. |
| [Buscar pregações](engenharia/evidencias/integracao-desktop-rag-t22.md) | Indexar sob demanda e com cancelamento transcrições VTT e manifestos locais no LanceDB embutido (vetores 768D com `EmbeddingGemma 300M` e FTS/BM25 em português), segmentar argumentos e sintetizar respostas via `agy` CLI apenas com citações temporizadas verificadas no banco (ou recusa explícita) e abrir o trecho citado diretamente no player local. |
| [Bíblia](guias/biblia-blivre.md) | Ler e buscar na BLIVRE offline, ajustar fonte, consultar créditos e retomar a passagem. As lacunas de cobertura ficam explícitas. |

O download requer internet; a segmentação semântica e a síntese em Buscar pregações requerem `agy` autenticado (enquanto a indexação determinística, os vetores 768D, o LanceDB e a busca de trechos funcionam localmente). Depois da preparação, leitura, reprodução e exportação funcionam com recursos locais. O manifesto da gravação guarda metadados técnicos e créditos. O piloto anterior de categorização monolítica por JSON e hubs de professores permanece retirado.

## Planejado (depende de implementação)

| Fluxo | Comportamento aprovado para implementação |
| --- | --- |
| [Avaliação e guia da busca em pregações (RAG)](planejamento/prds/busca-local-em-pregacoes-com-rag.md) | Construir conjunto versionado de 30–50 perguntas anotadas, executar benchmarks comparativos reproduzíveis nos cenários `(A)` BM25, `(B)` vetor 768D, `(C)` híbrido RRF e `(D)` com/sem contextualização LLM e publicar o relatório de métricas e o guia do fluxo (`T23`). A navegação de pregações a partir de versículos na Bíblia fica preparada nos metadados USFM para etapa futura. |

O desenvolvimento desktop é conferido no Fedora 44. Windows segue como alvo de distribuição. A adaptação Android está pausada desde 21/12/2026. A evidência móvel disponível cobre o demonstrador do player no M32. O plano registra o que falta testar no aplicativo completo e no Galaxy A20. [Estado das entregas](planejamento/plano.md)
