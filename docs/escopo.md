# Escopo do produto

O The Bible System serve para acompanhar palestras bíblicas e consultar a Bíblia no PC.

## Em uso

| Fluxo | Comportamento disponível |
| --- | --- |
| [Baixar mídia](guias/baixar-midia.md) | Consultar vídeos ou playlists do YouTube, escolher itens, qualidade e pasta. Baixar vídeo ou somente áudio com as faixas VTT brasileiras disponíveis, distinguindo publicadas e automáticas. |
| [Materiais](guias/player-e-cortes.md) | Abrir a pasta de uma gravação, reproduzir vídeo ou áudio local, acompanhar legendas e exportar o intervalo marcado como MP4 vertical legendado. |
| [Bíblia](guias/biblia-blivre.md) | Ler e buscar na BLIVRE offline, ajustar fonte, consultar créditos e retomar a passagem. As lacunas de cobertura ficam explícitas. |

O download requer internet. Depois da preparação, leitura, reprodução e exportação funcionam com recursos locais. O manifesto da gravação guarda metadados técnicos e créditos. O piloto anterior de categorização monolítica por JSON e hubs de professores permanece retirado.

## Planejado (depende de implementação)

| Fluxo | Comportamento aprovado para implementação |
| --- | --- |
| [Busca em pregações (RAG)](planejamento/prds/busca-local-em-pregacoes-com-rag.md) | Indexar localmente transcrições VTT e metadados do manifesto (LanceDB + embeddings 768D com `EmbeddingGemma 300M`), segmentar argumentos, contextualizar trechos e extrair referências bíblicas USFM via `agy` CLI, pesquisar por palavras e significado (BM25 + vetorial + RRF) e responder somente com citações temporizadas verificadas ou recusa explícita (`E10`–`E12`). A navegação de pregações a partir de versículos na Bíblia fica preparada nos metadados para etapa futura. |

O desenvolvimento desktop é conferido no Fedora 44. Windows segue como alvo de distribuição. A adaptação Android está pausada desde 21/12/2026. A evidência móvel disponível cobre o demonstrador do player no M32. O plano registra o que falta testar no aplicativo completo e no Galaxy A20. [Estado das entregas](planejamento/plano.md)
