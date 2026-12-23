# Plano de implementação — consulta de materiais

> Registro histórico. O [escopo vigente](../escopo.md) orienta o trabalho atual.

- Entregue à época · **E09 — Reprodução local e cortes para compartilhar**

  - Entregue à época · **T15** Abrir pasta, reproduzir mídia e exportar corte vertical com a legenda do YouTube.
    - Manter áudio com legenda como opção de download.
    - Identificar arquivos locais e permitir marcar o intervalo no player, editar e renderizar durante a reprodução.
    - Preservar ordem e intervalos da faixa VTT e validar o MP4 no Fedora.
    - Concluída em 30/11/2026. [Evidências de reprodução, cortes e download](../engenharia/evidencias/cortes-verticais.md#conferência-no-fedora-44).
    - Correção da sincronização solicitada em 30/11/2026. O player e o exportador usam as marcas internas do VTT bruto para revelar as palavras no tempo da fonte, com até 15 palavras nas faixas progressivas. A conferência inclui o vídeo de Gálatas 5 da imagem. [Evidências da correção](../engenharia/evidencias/cortes-verticais.md#correção-da-sincronização).
    - Revisão do MP4 solicitada em 30/11/2026. Preservar caracteres e tempos da legenda ao exportar, mostrar a prévia 9:16 no intervalo selecionado e apresentar porcentagem e tempo restante estimado durante a codificação. [Evidências da formatação, prévia e progresso](../engenharia/evidencias/cortes-verticais.md#formatação-da-exportação-prévia-e-progresso).
    - Composição editorial solicitada em 30/11/2026. Adaptar o fundo do carrossel Lazarus ao corte vertical, editar o texto âncora, baixar a miniatura com o vídeo e apresentar os créditos da gravação com o título do manifesto. [Composição e créditos](../engenharia/evidencias/cortes-verticais.md#composição-editorial-e-créditos).
    - Controles de reprodução solicitados pelo usuário. Campos de início/fim em minutos e segundos, modo só áudio com legenda, atalhos de teclado e legenda arrastável com posição compartilhada pela prévia e pelo MP4. [Controles do player](../engenharia/evidencias/cortes-verticais.md#controles-do-player-e-posição-da-legenda).
    - Ajuste de fonte solicitado em 01/12/2026. Botão Aa com redução, aumento e restauração de 100%, entre 50% e 200%, compartilhado pelo player, tela cheia, prévia e exportação. Verificado no Tauri/Fedora em 1100 e 380 px e em quadros decodificados do MP4. [Funcionamento e evidências](../engenharia/evidencias/cortes-verticais.md#verificação-do-ajuste-de-fonte).
    - Correção visual solicitada em 01/12/2026. A área de áudio ocupa toda a largura; imagem e legenda permanecem centralizadas quando a altura é limitada. O ícone acompanha os eventos de reprodução, pausa e fim. [Correção e regressão no Fedora](../engenharia/evidencias/cortes-verticais.md#centralização-e-ícone-de-reprodução).
    - Revisão das barras e feedback de avanço em 01/12/2026. Volume e timeline compartilham uma trilha alinhada à bolinha; avançar cinco segundos aplica um pulso de escala ao ícone, por clique ou teclado. Tipagem, lint, build e conferência dos estilos no WebKit passaram. A regressão integrada, antes impedida no GTK, passou na entrega do ajuste de fonte em 1100 e 380 px. [Detalhes da revisão](../engenharia/evidencias/cortes-verticais.md#barras-e-feedback-de-avanço).
    - Encerramento integrado por solicitação do usuário. Quatro transições e três frases, com sorteio padrão e seleção manual independente. Tiago 1:22 é o versículo fixo, conforme a revisão do usuário. A prévia e o MP4 incluem a cartela de 4,8 s. [Funcionamento e evidências](../engenharia/evidencias/cortes-verticais.md#encerramento-dos-cortes).

## Histórico do planejamento anterior

Revisado em 12/11/2026 por decisão do usuário. Este é o checklist único do projeto.
A prioridade é encontrar conteúdos dos materiais, consultar suas fontes e navegar
entre trechos e passagens. O leitor offline existente é a base já entregue na T03;
o histórico de preparação continua nos documentos da entrega. A mudança de escopo
está registrada em [decisões de escopo](decisoes-de-escopo.md).

A ordem abaixo é a nova sequência. Os IDs existentes são preservados, mesmo fora
da ordem numérica. Em 12/11/2026 o usuário autorizou antecipar a T14, ferramenta
Python de obtenção, sem aguardar T08/T09; as demais tarefas mantêm seu escopo.
Incluir uma tarefa não autoriza sua implementação: começar cada incremento
conforme [AGENTS.md](../../AGENTS.md) e registrar evidências antes de marcar `[x]`.
Os bullets são requisitos da tarefa, sem checkboxes próprios.

Refinamento documental de 12/11/2026: a [categorização dos materiais](categorizacao-materiais.md)
registra análise integral, VTT como fonte, contextos contínuos, relatos/testemunhos,
referências relacionadas e feedback pessoal. O recorte abaixo substitui a preparação
anterior de vários materiais na T08 por um teste único de transcrição. A skill será
de processamento de transcrições, sem pesquisa e inclusão de materiais; o usuário
fornecerá os links para a ferramenta da T14. Aquele refinamento não executou as
tarefas; posteriormente, na mesma data, o usuário antecipou a T14 conforme registro abaixo.

- Entregue à época · **E04 — Preparação, busca e consulta dos materiais**

  - Entregue à época · **T08** Testar o processamento e a categorização de uma transcrição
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

    - Execução adicional da skill solicitada em 14/11/2026 sobre a nova faixa `content.pt-orig.readable.vtt`, obtenção `20261114T221629Z-306d112af7e0`: resultado local em `tests/pastor-daniel-arquivos/categorization.json` com 1.935 cues, 6 contextos, 163 ocorrências e 216 alvos. Schema v2, vínculos, seletores, hashes, manifesto e mapa aprovados; disponibilidade dos 216 endereços na BLIVRE conferida. Auditoria e limites em `categorization.audit.md` e `categorization.validation.json` na mesma pasta privada. Fim interrompido, sugestões/candidatas e versificação não mapeada preservados; sem conferência de mídia, importação no aplicativo ou alteração de código.

  - Entregue à época · **T09** Entregar pesquisa, player, hubs e navegação entre conteúdos
    - Consumir na aplicação o arquivo de categorização validado na T08, resolvendo as falas e posições pela fonte VTT correspondente.
    - Preparar busca textual local indexada nos metadados e transcrições e buscar por palavras, passagens e professor; exibir material, fonte e trecho que motivou cada resultado.
    - Abrir o material na posição citada a partir da Bíblia e retornar à passagem usando os mesmos vínculos.
    - Reproduzir áudio e vídeo local quando disponíveis, mostrando citações atuais/próximas e separando legendas publicadas e automáticas.
    - Exibir a transcrição sincronizada e resolver a fala contínua completa do mesmo VTT, com navegação por citações internas, relatos/testemunhos e retomadas; manter referências de apoio acessíveis pelo contexto.
    - Abrir Materiais relacionados em Todos, agrupado por material/contexto e com explicações primeiro; oferecer filtros de menções breves, relatos/testemunhos e relacionados, distinguindo candidatas sem duplicar resultados.
    - Oferecer feedback pessoal discreto e opcional por vínculo/alvo, com aprovação, indicação de correspondência incorreta e revisão/desfazer; preservar esses dados offline na reimportação/reprocessamento sem alterar a fonte ou revisão global.
    - Oferecer hubs de professores com filtros, origem explícita e contagem de materiais distintos disponíveis localmente.
    - Permitir comparar versões e materiais sem classificar interpretações ou divergências teológicas.
    - Na aba Materiais, abrir pelo acervo com uma entrada por fonte completa. Ao selecionar o material, listar os contextos da revisão escolhida para consulta e reprodução.
    - Validar busca, navegação, repetições e avanço/retorno no Fedora, com reabertura sem rede; ampliar o piloto somente após essa conferência.
    - Concluída no Fedora em 13/11/2026. Usuário autorizou revisão local rastreável e consulta na BLIVRE com correspondência não verificada visível; confirmou a sincronização observada entre texto e áudio. A operação de intuitividade aplica o novo DESIGN.md com abas/painéis móveis, redimensionáveis e persistentes, Bíblias independentes e contexto dedicado com mídia fixa. Tipagem, lint, builds, 12 testes nativos, suítes Node/Python e as três automações Tauri offline passaram, incluindo 380 px e texto a 200%. Sem commit/push; Windows e Android não validados. Ver [consulta e proveniência](consulta-materiais-t09.md), [UX e verificações](operacao-intuitividade-t09.md) e [pesquisa](pesquisas/pesquisa-consulta-materiais.md).

    - Simplificação autorizada em 13/11/2026: retirada somente a categorização de Assuntos da skill, contrato v2 e aplicação, com migração SQLite 5 preservando os demais dados. Conteúdo da pasta privada do piloto apagado a pedido do usuário. Skill validada, 21 testes Python, 13 testes Rust, suítes Node, tipagem/lint/build e três automações Tauri offline aprovados com fixture sintética, incluindo 380 px e texto a 200%. Sem nova análise por IA. Depois da limpeza do material no banco, o usuário autorizou commit e push da entrega acumulada. Ver [registro da simplificação](simplificacao-assuntos.md).

    - Integração local solicitada em 21/11/2026: nova `categorization.json` instalada pelo mecanismo existente, com `consultation.json` privado sem modificar a análise. 1.935 cues, 6 contextos, 163 ocorrências, 216 alvos e duas mídias cujos hashes conferem com o manifesto; ID de consulta derivado do hash da análise para idempotência. Validação completa, busca, reprodução de áudio/vídeo e reabertura sem a variável de instalação aprovadas no executável Fedora; uma revisão persistida sem duplicação. Ver [registro da instalação](consulta-materiais-t09.md#material-instalado-em-21112026). Sem código novo, download ou nova IA. Versificação e alinhamento continuam não verificados; conteúdo fora do Git.

    - Navegação pelo acervo solicitada após a instalação do material de Daniel Lopez. Uma entrada por fonte, com abertura dos seus contextos e escolha de revisão quando disponível. Verificada no Tauri offline com a pregação real e os seis contextos, além da automação sintética em janela normal e 380 px com texto a 200%. Check, build, três suítes Node, 14 testes Rust e Clippy aprovados. Evidências no [registro da navegação](consulta-materiais-t09.md#navegação-por-material-e-contexto).

  - Entregue à época · **T14** Obter materiais do YouTube com núcleo Python integrado ao aplicativo
    - Receber os links fornecidos pelo usuário, sem skill de pesquisa ou seleção de fontes.
    - Obter transcrições VTT e áudio; permitir escolher também o vídeo completo, informando seu tamanho e maior uso de armazenamento antes da obtenção.
    - Preservar origem, idioma, natureza da faixa e identificação dos arquivos para alimentar a skill de processamento de transcrições, mantendo a obtenção separada da categorização por IA. A revisão de 13/11/2026 integra a obtenção como feature do aplicativo, substituindo a interface independente como entrada principal.
    - Verificar obtenção, falhas e reexecução sem sobrescrever arquivos ou revisões silenciosamente. O usuário autorizou fontes descartáveis para os testes em vez de fornecer links próprios; fará também a conferência manual.
    - Entrega antecipada autorizada em 12/11/2026: áudio original/MP3 com qualidade, vídeo opcional, VTT separados por origem, múltiplos links e seleção de playlists, destino por vídeo e revisões preservadas. Após HTTP 429 no teste manual, o usuário restringiu as transcrições a português, espanhol e inglês; variantes incluídas, espera de 5 s por VTT e interrupção do lote no primeiro 429. Evidências, arquitetura e limites em [obtenção de materiais](../engenharia/evidencias/obtencao-materiais.md). T08/T09 não foram iniciadas; commit/push da T14 autorizados pelo usuário em 12/11/2026.
    - Ajuste do VTT após conferência visual: preservar a fonte bruta e gerar cópia legível com mapa de proveniência; incluir preparação local dos arquivos existentes sem rede. A conferência do vídeo indicado produziu 1.935 trechos a partir de 3.869 cues progressivos, com os mesmos textos da referência na mesma ordem; suíte ampliada para 31 testes.
    - Integração solicitada em 13/11/2026 e verificada em 13–14/11/2026: aba **Extrair materiais** no Tauri, reutilizando o mesmo núcleo Python sem janela Tkinter; controles de links/playlists, qualidades, destino, estimativas, progresso/log, cancelamento e VTT local. Downloads de transcrição restritos a `pt-BR`, com origens preservadas e ausência explícita, sem fallback para `pt` genérico. Tipagem/lint/build, três suítes Node, 38 testes Python, 13 testes Rust, Clippy, builds nativos e automações offline de extração, workspace/player e leitor aprovados, incluindo 380 px e texto a 200%. Ajustado somente o clique WebDriver da regressão do leitor após timeout na sequência de ponteiro; lógica do leitor preservada. Dependências Python/mídia externas permanecem necessárias; diálogo nativo e download de link real aguardam conferência manual. Windows/Android não validados; sem commit/push desta atualização. Evidências em [integração da extração](../engenharia/evidencias/integracao-extracao-t14.md).
    - Correção solicitada em 14/11/2026: o vídeo brasileiro informado pelo usuário oferecia a transcrição sob `pt-orig`/`pt`, descartadas pelo filtro literal. Aceitar a original somente com metadados `pt-BR`, preferir `pt-BR` → `pt-orig` → `pt` por origem e preservar códigos/evidência sem duplicar aliases. Removida a seção manual e seus comandos da aplicação; todo VTT baixado gera automaticamente cópia legível e mapa, com falha explícita se a preparação não concluir. O mesmo vídeo foi verificado com uma única transcrição e estado completo em pasta temporária, sem baixar mídias ou alterar os arquivos anteriores. Check/build, 44 testes Python, 13 Rust, Clippy, três suítes Node e automação da aba no Tauri em janela normal e 380 px (texto a 200%) aprovados. Evidências e verificações em [integração da extração](../engenharia/evidencias/integracao-extracao-t14.md). Commit/push ainda dependem de autorização desta atualização.

- Em aberto à época · **E05 — Entrada e compartilhamento de materiais** (retirado do escopo atual)

  - Em aberto à época · **T10** Entregar importação e exportação de materiais e pacotes
    - Definir formatos, compatibilidade e limites conforme o [contrato](relacoes-e-importacao.md).
    - Permitir arquivos de outros usuários, incluindo vídeos; informar espaço necessário e codecs aceitos, sem converter ou descartar o original silenciosamente.
    - Validar formato, hashes, referências e proveniência antes de importar em transação, preservando IDs e revisões sem duplicar registros.
    - Manter mídias em arquivos e processar grandes volumes sob demanda, com progresso e cancelamento, sem carregar todo o acervo na memória.
    - Testar reimportação, conflitos, corrupção, interrupção e entradas maliciosas, preservando a biblioteca anterior nas falhas.

- Em aberto à época · **E06 — Ampliação da descoberta de conteúdos** (retirado do escopo atual)

  - Em aberto à época · **T11** Ampliar a consulta e as relações entre materiais
    - Usar os resultados do piloto para priorizar melhorias da busca, dos filtros e da abertura de evidências.
    - Integrar conteúdos contextuais e testemunhos como materiais com autoria, fonte e trechos consultáveis, quando selecionados para o acervo.
    - Oferecer navegação por relações existentes entre passagens, materiais e professores; um grafo pode apresentar esses vínculos, sem inferir relações transitivas como fatos.
    - Preservar a origem de sugestões produzidas na preparação por IA e permitir pendências quando não houver evidência suficiente.
    - Verificar no Fedora os critérios de relevância, integridade e operação offline antes de ampliar o acervo.

- Em aberto à época · **E07 — Edições bíblicas consolidadas**

  - Em aberto à época · **T13** Adicionar versões bíblicas consolidadas após a consulta de materiais
    - Quando houver autorização específica, pesquisar edições consolidadas, incluindo a família King James indicada pelo usuário, confirmando idioma, edição exata e qualidade antes da escolha.
    - Manter somente edições publicadas e adequadamente conferidas no aplicativo; a base atual contém BLIVRE, e a edição em rascunho foi retirada.
    - Registrar fonte, créditos, condições de uso, cobertura dos cânones e identidade de versificação; não completar lacunas misturando textos.
    - Preparar e validar os pacotes bíblicos e a navegação dos materiais entre edições, sem presumir equivalência de referências por numeração igual.
    - Testar no Fedora instalação, leitura, pesquisa, migração, referências e reabertura offline.

- Em aberto à época · **E08 — Leitura focada**

  - Em aberto à época · **T07** Entregar leitura palavra a palavra
    - Confirmar modo manual/automático, velocidade e controles após a base de consulta de materiais.
    - Implementar tela cheia com avanço e retorno por palavra inteira do texto bíblico, preservando contexto e referência.
    - Manter acesso aos materiais relacionados à passagem e preservar a edição e a referência do texto durante os avanços.
    - Validar comportamento, teclado, foco, acessibilidade e consumo no Fedora.

- Em aberto à época · **E03 — Validação final nos dispositivos móveis** (pausado em 21/12/2026 para refino no PC)

  - Em aberto à época · **T05** Entregar e validar o APK no Galaxy A20 ao final
    - **Pausada em 21/12/2026:** o usuário decidiu interromper a validação final nos dispositivos móveis e a adaptação móvel em andamento para refinar antes o que já existe no PC. O registro do demonstrador no M32 e as pendências do A20 permanecem preservados para retomada posterior.
    - Em 01/12/2026, o usuário autorizou antecipar um teste no Samsung **M32 de Nathalie**, além do aparelho mínimo A20, e escolheu um APK separado focado no player com mídia demonstrativa. SDK/NDK e automação preparados; APK compilado e instalado. A automação no M32 real passou para reprodução, modo áudio, CC, fonte, arraste por toque, tela cheia horizontal e retorno por Voltar ou pelo player, preservando posição e reprodução. O aplicativo completo, importação/exportação e a validação do A20 continuam pendentes. [Evidências](../engenharia/evidencias/teste-player-m32.md), [preparação](../engenharia/evidencias/preparacao-ambiente.md#preparação-do-apk-demonstrativo-do-player) e [recorte](../../tests/mobile-player/README.md).
    - Executar por último, depois das funcionalidades acima e de seus testes no PC; preparar SDK/NDK e registrar Android/WebView do aparelho.
    - Adaptar navegação, leitura, seleção de arquivos, espaço ocupado por vídeos e ciclo de vida ao celular.
    - Gerar o APK e automatizar instalação e fluxos offline com Appium + UiAutomator2 no A20 real, incluindo busca de materiais, player, importação e leitura focada.
    - Validar tela cheia horizontal pelo ícone do player, ajuste e arraste da legenda, controles por toque, rotação e saída pelo Voltar sem perder posição ou estado de reprodução. O Wry 0.57.2 usado hoje encerra o pedido de tela cheia no cliente Android; a integração nativa e a orientação permanecem pendentes. [Pesquisa e roteiro de teste](../engenharia/evidencias/cortes-verticais.md#tela-cheia-horizontal-no-android).
    - Medir memória, responsividade, armazenamento e bateria com acervo identificado; testar interrupção, retomada, pouco espaço e falhas de importação.
    - Conferir instalação e execução nos alvos desktop do MVP antes da validação mobile final; documentar limitações por plataforma e corrigir os problemas encontrados.

Em 01/12/2026, após aprovar o teste do player no M32, o usuário autorizou a
adaptação **do aplicativo completo** ao Android: leitura e busca bíblicas offline,
download de mídia e VTT com escolha de pasta, abertura de materiais e exportação
de cortes com o mesmo design do PC. Esse pedido antecipa a implementação móvel;
não encerra T05 nem substitui a validação posterior no A20. A integração e as
verificações estão em andamento; os testes do demonstrador não validam esses fluxos.
