# Plano de implementação — consulta de materiais

Revisado em 12/11/2026 por decisão do usuário. Este é o checklist único do projeto.
A prioridade é encontrar conteúdos dos materiais, consultar suas fontes e navegar
entre trechos e passagens. O leitor offline existente é a base já entregue na T03;
o histórico de preparação continua nos documentos da entrega. A mudança de escopo
está registrada em [decisões de escopo](decisoes-de-escopo.md).

A ordem abaixo é a nova sequência. Os IDs existentes são preservados, mesmo fora
da ordem numérica. Em 12/11/2026 o usuário autorizou antecipar a T14, ferramenta
Python de obtenção, sem aguardar T08/T09; as demais tarefas mantêm seu escopo.
Incluir uma tarefa não autoriza sua implementação: começar cada incremento
conforme [AGENTS.md](../AGENTS.md) e registrar evidências antes de marcar `[x]`.
Os bullets são requisitos da tarefa, sem checkboxes próprios.

Refinamento documental de 12/11/2026: a [categorização dos materiais](categorizacao-materiais.md)
registra análise integral, VTT como fonte, contextos contínuos, relatos/testemunhos,
referências relacionadas e feedback pessoal. O recorte abaixo substitui a preparação
anterior de vários materiais na T08 por um teste único de transcrição. A skill será
de processamento de transcrições, sem pesquisa e inclusão de materiais; o usuário
fornecerá os links para a ferramenta da T14. Aquele refinamento não executou as
tarefas; posteriormente, na mesma data, o usuário antecipou a T14 conforme registro abaixo.

- [x] **E04 — Preparação, busca e consulta dos materiais**

  - [x] **T08** Testar o processamento e a categorização de uma transcrição
    - Usar somente uma palestra do Pastor Daniel como fonte de teste inicial. O usuário forneceu `tests/pastor-daniel-arquivos` e escolheu `transcripts/automatic/0001/content.pt.readable.vtt`; áudio e vídeo permanecem disponíveis localmente, sem conferência obrigatória de áudio.
    - Criar a skill de processamento de transcrições conforme as [regras de categorização](categorizacao-materiais.md) e o [contrato](relacoes-e-importacao.md), sem pesquisa ou seleção de materiais.
    - Processar a transcrição VTT inteira em uma solicitação à IA, sem detectores de citações em Python nem divisão em blocos; identificar contextos contínuos, citações explícitas e indiretas, passagens de apoio, relatos/testemunhos sustentados pela fala.
    - Definir e gerar o arquivo estruturado de categorização (JSON/JSONL versionado) que a aplicação consumirá na T09, com proveniência e seletores do VTT, sem copiar falas por contexto ou ocorrência.
    - Conferir o arquivo gerado contra a transcrição e validar sua estrutura, referências e localizadores; preservar repetições, ambiguidades e revisões, distinguir passagens principais, de apoio e candidatas, sem exigir conferência do áudio.
    - Piloto revisado em 13/11/2026: JSON estruturalmente válido (67 ocorrências, 92 alvos), mas pendente de correções semânticas em candidatas, contextos contínuos e repetições. Evidências em [revisão da categorização](revisao-categorizacao-t08.md); T08 permanece aberta.
    - Skill e contrato textual esclarecidos em 13/11/2026, com os seis critérios e auditoria semântica explícitos, sem arquivar o prompt anterior por decisão do usuário. Nova categorização e conferência ainda pendentes; ver [processamento de transcrições](processamento-transcricoes.md).
    - Nova execução em 13/11/2026: faixa integral categorizada em `tests/pastor-daniel-arquivos/categorization.t08.json` (8 contextos, 164 ocorrências, 226 alvos). Usuário autorizou concluir sem o manifesto correto; estrutura, seletores, vínculos, hashes disponíveis, mapa e disponibilidade dos endereços conferidos separadamente. Validador completo acusa divergência do manifesto; T08 permanece aberta. Evidências e limites no registro de processamento.
    - Revisão independente da nova saída: correções anteriores confirmadas; pendentes aliases que confundem temas opostos, precisão de dois intervalos de 1 Coríntios 12 e a proveniência do manifesto. Ver [revisão r2](revisao-categorizacao-t08-r2.md).

    - Encerramento do piloto autorizado pelo usuário em 13/11/2026, incluindo commit e push, com aceitação explícita das limitações apontadas na revisão r2. A conclusão é da preparação/teste da skill, não aprovação integral do pacote: manifesto divergente, aliases temáticos e precisão dos dois intervalos permanecem registrados para correção antes do consumo definitivo. T09 não iniciada.

  - [x] **T09** Entregar pesquisa, player, hubs e navegação entre conteúdos
    - Consumir na aplicação o arquivo de categorização validado na T08, resolvendo as falas e posições pela fonte VTT correspondente.
    - Preparar busca textual local indexada nos metadados e transcrições e buscar por palavras, passagens e professor; exibir material, fonte e trecho que motivou cada resultado.
    - Abrir o material na posição citada a partir da Bíblia e retornar à passagem usando os mesmos vínculos.
    - Reproduzir áudio e vídeo local quando disponíveis, mostrando citações atuais/próximas e separando legendas publicadas e automáticas.
    - Exibir a transcrição sincronizada e resolver a fala contínua completa do mesmo VTT, com navegação por citações internas, relatos/testemunhos e retomadas; manter referências de apoio acessíveis pelo contexto.
    - Abrir Materiais relacionados em Todos, agrupado por material/contexto e com explicações primeiro; oferecer filtros de menções breves, relatos/testemunhos e relacionados, distinguindo candidatas sem duplicar resultados.
    - Oferecer feedback pessoal discreto e opcional por vínculo/alvo, com aprovação, indicação de correspondência incorreta e revisão/desfazer; preservar esses dados offline na reimportação/reprocessamento sem alterar a fonte ou revisão global.
    - Oferecer hubs de professores com filtros, origem explícita e contagem de materiais distintos disponíveis localmente.
    - Permitir comparar versões e materiais sem classificar interpretações ou divergências teológicas.
    - Validar busca, navegação, repetições e avanço/retorno no Fedora, com reabertura sem rede; ampliar o piloto somente após essa conferência.
    - Concluída no Fedora em 13/11/2026. Usuário autorizou revisão local rastreável e consulta na BLIVRE com correspondência não verificada visível; confirmou a sincronização observada entre texto e áudio. A operação de intuitividade aplica o novo DESIGN.md com abas/painéis móveis, redimensionáveis e persistentes, Bíblias independentes e contexto dedicado com mídia fixa. Tipagem, lint, builds, 12 testes nativos, suítes Node/Python e as três automações Tauri offline passaram, incluindo 380 px e texto a 200%. Sem commit/push; Windows e Android não validados. Ver [consulta e proveniência](consulta-materiais-t09.md), [UX e verificações](operacao-intuitividade-t09.md) e [pesquisa](pesquisas/pesquisa-consulta-materiais.md).

    - Simplificação autorizada em 13/11/2026: retirada somente a categorização de Assuntos da skill, contrato v2 e aplicação, com migração SQLite 5 preservando os demais dados. Conteúdo da pasta privada do piloto apagado a pedido do usuário. Skill validada, 21 testes Python, 13 testes Rust, suítes Node, tipagem/lint/build e três automações Tauri offline aprovados com fixture sintética, incluindo 380 px e texto a 200%. Sem nova análise por IA. Depois da limpeza do material no banco, o usuário autorizou commit e push da entrega acumulada. Ver [registro da simplificação](simplificacao-assuntos.md).

  - [x] **T14** Criar a ferramenta Python de obtenção de materiais do YouTube
    - Receber os links fornecidos pelo usuário, sem skill de pesquisa ou seleção de fontes.
    - Obter transcrições VTT e áudio; permitir escolher também o vídeo completo, informando seu tamanho e maior uso de armazenamento antes da obtenção.
    - Preservar origem, idioma, natureza da faixa e identificação dos arquivos para alimentar a skill de processamento de transcrições, mantendo a obtenção separada da categorização por IA e do aplicativo offline.
    - Verificar obtenção, falhas e reexecução sem sobrescrever arquivos ou revisões silenciosamente. O usuário autorizou fontes descartáveis para os testes em vez de fornecer links próprios; fará também a conferência manual.
    - Entrega antecipada autorizada em 12/11/2026: áudio original/MP3 com qualidade, vídeo opcional, VTT separados por origem, múltiplos links e seleção de playlists, destino por vídeo e revisões preservadas. Após HTTP 429 no teste manual, o usuário restringiu as transcrições a português, espanhol e inglês; variantes incluídas, espera de 5 s por VTT e interrupção do lote no primeiro 429. Evidências, arquitetura e limites em [obtenção de materiais](obtencao-materiais.md). T08/T09 não foram iniciadas; commit/push da T14 autorizados pelo usuário em 12/11/2026.
    - Ajuste do VTT após conferência visual: preservar a fonte bruta e gerar cópia legível com mapa de proveniência; incluir preparação local dos arquivos existentes sem rede. A conferência do vídeo indicado produziu 1.935 trechos a partir de 3.869 cues progressivos, com os mesmos textos da referência na mesma ordem; suíte ampliada para 31 testes.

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
    - Oferecer navegação por relações existentes entre passagens, materiais e professores; um grafo pode apresentar esses vínculos, sem inferir relações transitivas como fatos.
    - Preservar a origem de sugestões produzidas na preparação por IA e permitir pendências quando não houver evidência suficiente.
    - Verificar no Fedora os critérios de relevância, integridade e operação offline antes de ampliar o acervo.

- [ ] **E07 — Edições bíblicas consolidadas**

  - [ ] **T13** Adicionar versões bíblicas consolidadas após a consulta de materiais
    - Executar depois de T08 → T09 → T10 → T11, com a T14 já antecipada; pesquisar edições consolidadas, incluindo a família King James indicada pelo usuário, confirmando idioma, edição exata e qualidade antes da escolha.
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
