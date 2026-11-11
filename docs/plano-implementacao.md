# Plano de implementação — consulta de materiais

Revisado em 11/11/2026 por decisão do usuário. Este é o checklist único do projeto.
A prioridade é encontrar conteúdos dos materiais, consultar suas fontes e navegar
entre trechos e passagens. O leitor offline existente é a base já entregue na T03;
o histórico de preparação continua nos documentos da entrega. A mudança de escopo
está registrada em [decisões de escopo](decisoes-de-escopo.md).

A ordem abaixo é a nova sequência. Os IDs existentes são preservados, mesmo fora
da ordem numérica. T11 aparece uma única vez. A nova tarefa de versões bíblicas é
T13. Incluir uma tarefa não autoriza sua implementação: começar cada incremento
conforme [AGENTS.md](../AGENTS.md) e registrar evidências antes de marcar `[x]`.
Os bullets são requisitos da tarefa, sem checkboxes próprios.

- [ ] **E04 — Preparação, busca e consulta dos materiais**

  - [ ] **T08** Preparar a ingestão e o piloto de materiais
    - Escolher autores, fontes, condições de uso e formatos de aproximadamente cinco podcasts e alguns vídeos, com uma ou duas pessoas por material.
    - Criar a skill de pesquisa e inclusão de materiais e seguir o [contrato](relacoes-e-importacao.md).
    - Registrar materiais, versões, arquivos, trechos, professores e temas com IDs estáveis e proveniência, sem identificar falantes por áudio/vídeo.
    - Preparar o acervo fora do leitor: áudio e legendas como opção econômica; permitir escolher também o vídeo completo, indicando seu tamanho e maior consumo de armazenamento antes da obtenção.
    - Preparar busca textual local nos metadados e textos/transcrições, preservando posições verificáveis para abrir os resultados.
    - Gerar e revisar citações explícitas e indiretas; preservar repetições, ambiguidades e revisões manuais antes de disponibilizar o piloto offline.

  - [ ] **T09** Entregar pesquisa, player, hubs e navegação entre conteúdos
    - Buscar conteúdos por palavras, passagens, professor e assunto; exibir material, fonte e trecho que motivou cada resultado.
    - Abrir o material na posição citada a partir da Bíblia e retornar à passagem usando os mesmos vínculos.
    - Reproduzir áudio e vídeo local quando disponíveis, mostrando citações atuais/próximas e separando legendas publicadas e automáticas.
    - Oferecer hubs de professores e temas com filtros, escopo explícito e contagem de materiais distintos disponíveis localmente.
    - Permitir comparar versões e materiais sem classificar interpretações ou divergências teológicas.
    - Validar busca, navegação, repetições e avanço/retorno no Fedora, com reabertura sem rede; ampliar o piloto somente após essa conferência.

- [ ] **E05 — Entrada e compartilhamento de materiais**

  - [ ] **T10** Entregar importação e exportação de materiais e pacotes
    - Definir formatos, compatibilidade e limites conforme o [contrato](relacoes-e-importacao.md).
    - Permitir arquivos de outros usuários, incluindo vídeos; informar espaço necessário e codecs aceitos, sem converter ou descartar o original silenciosamente.
    - Validar formato, hashes, referências e proveniência antes de importar em transação, preservando IDs e revisões sem duplicar registros.
    - Manter mídias em arquivos e processar grandes volumes sob demanda, com progresso e cancelamento, sem carregar todo o acervo na memória.
    - Testar reimportação, conflitos, corrupção, interrupção e entradas maliciosas, preservando a biblioteca anterior nas falhas.

- [ ] **E06 — Ampliação da descoberta de conteúdos**

  - [ ] **T11** Ampliar a consulta e as relações entre materiais
    - Usar os resultados do piloto para priorizar melhorias da busca, dos filtros e da abertura de evidências.
    - Integrar conteúdos contextuais e testemunhos como materiais com autoria, fonte e trechos consultáveis, quando selecionados para o acervo.
    - Oferecer navegação por relações existentes entre passagens, materiais, professores e temas; um grafo pode apresentar esses vínculos, sem inferir relações transitivas como fatos.
    - Preservar a origem de sugestões produzidas na preparação por IA e permitir pendências quando não houver evidência suficiente.
    - Verificar no Fedora os critérios de relevância, integridade e operação offline antes de ampliar o acervo.

- [ ] **E07 — Edições bíblicas consolidadas**

  - [ ] **T13** Adicionar versões bíblicas consolidadas após a consulta de materiais
    - Executar depois de T08–T11; pesquisar edições consolidadas, incluindo a família King James indicada pelo usuário, confirmando idioma, edição exata e qualidade antes da escolha.
    - Manter somente edições publicadas e adequadamente conferidas no aplicativo; a base atual contém BLIVRE, e a edição em rascunho foi retirada.
    - Registrar fonte, créditos, condições de uso, cobertura dos cânones e identidade de versificação; não completar lacunas misturando textos.
    - Preparar e validar os pacotes bíblicos e a navegação dos materiais entre edições, sem presumir equivalência de referências por numeração igual.
    - Testar no Fedora instalação, leitura, pesquisa, migração, referências e reabertura offline.

- [ ] **E08 — Leitura focada**

  - [ ] **T07** Entregar leitura palavra a palavra
    - Confirmar modo manual/automático, velocidade e controles após a base de consulta de materiais.
    - Implementar tela cheia com avanço e retorno por palavra inteira do texto bíblico, preservando contexto e referência.
    - Manter acesso aos materiais relacionados à passagem e preservar a edição e a referência do texto durante os avanços.
    - Validar comportamento, teclado, foco, acessibilidade e consumo no Fedora.

- [ ] **E03 — Validação final nos dispositivos móveis**

  - [ ] **T05** Entregar e validar o APK no Galaxy A20 ao final
    - Executar por último, depois das funcionalidades acima e de seus testes no PC; preparar SDK/NDK e registrar Android/WebView do aparelho.
    - Adaptar navegação, leitura, seleção de arquivos, espaço ocupado por vídeos e ciclo de vida ao celular.
    - Gerar o APK e automatizar instalação e fluxos offline com Appium + UiAutomator2 no A20 real, incluindo busca de materiais, player, importação e leitura focada.
    - Medir memória, responsividade, armazenamento e bateria com acervo identificado; testar interrupção, retomada, pouco espaço e falhas de importação.
    - Conferir instalação e execução nos alvos desktop do MVP antes da validação mobile final; documentar limitações por plataforma e corrigir os problemas encontrados.
