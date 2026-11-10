# Requisitos — The Bible System

Atualizado em 10/11/2026. Documento inicial em construção com o usuário.
**Confirmado** representa pedido ou resposta explícita; **proposta** ainda requer decisão.
Uma funcionalidade confirmada para a visão do produto não está automaticamente no MVP.

Estado atual: E02 iniciado pela preparação T02; funcionalidades ainda não implementadas. Foi autorizada a criação do esqueleto
de pastas, configurações, contratos iniciais e documentos de arquitetura/design.
Em 10/11/2026, o usuário também autorizou instalar dependências, gerar lockfiles e
verificar o esqueleto. Essa era a autorização do esqueleto. Na execução do E02, o usuário confirmou
busca textual offline, ajuste de fonte e retomada no primeiro leitor, backup posterior,
aprovou tons/composição e autorizou explicitamente os snapshots das três edições.
Depois da conferência da NVA, decidiu adiar sua inclusão: primeiro leitor com BLIVRE e BPM.
Escopo e critérios em [primeiro leitor](primeiro-leitor.md); concluir T02 antes da T03.
Ver limites em [AGENTS.md](../AGENTS.md), tarefas no [plano de implementação](plano-implementacao.md), a direção visual inicial em
[DESIGN.md](../DESIGN.md) e os resultados em [preparação do ambiente](preparacao-ambiente.md).

## 1. Propósito

Relacionar a Bíblia a conteúdos de mestres e outros autores, inicialmente brasileiros,
para aprofundar a compreensão da graça de Deus e de Jesus. A leitura deve permitir
explorar costumes, crenças, acontecimentos e consequências históricas, com curiosidades,
perguntas e aplicações práticas relevantes ao trecho.

A experiência precisa ser intuitiva para públicos diversos e útil em crises, com
pouca energia e sem conexão. O conteúdo deve manter sua origem acessível ao leitor.

## 2. Decisões confirmadas

| ID | Decisão | Consequência |
| --- | --- | --- |
| D01 | Instalável em Windows e Linux no MVP | Substitui o pedido inicial de MVP apenas no navegador; não exige abrir `file://`. |
| D02 | Preparação inicial com internet; uso posterior offline | Instalação e obtenção de acervo podem ocorrer online. A leitura do acervo instalado funciona sem conexão. |
| D03 | APK Android já no MVP | A entrega Android não pode ser adiada para depois do MVP. |
| D04 | Samsung Galaxy A20 como aparelho mínimo de referência | Validar memória, responsividade e consumo nesse aparelho; Android/WebView exatos ainda pendentes. |
| D05 | Cânones protestante e católico | Modelo de dados deve admitir ambos, sem presumir lista única de livros ou numeração universal. |
| D06 | Três versões bíblicas iniciais, com escolha delegada ao agente | Selecionadas BLIVRE, NVA e BPM; cobertura, fontes e ressalva editorial da BPM em [acervo inicial](acervo-inicial.md). |
| D07 | Base primeiro; leitura palavra a palavra depois | Primeiro incremento: ler a Bíblia e selecionar edição/cânon/livro/capítulo. Dicionários continuam na evolução da base. |
| D08 | Stack antes da pesquisa profunda de repositórios; pesquisa antes de implementar | Referências podem usar outras tecnologias; não é obrigatório reutilizar seu código. |
| D09 | Stack consolidada no início, com React | Tauri 2 + React + TypeScript + Vite + SQLite. Sem prova técnica como condição de escolha. |
| D10 | Testar primeiro no Fedora 44, depois no Galaxy A20 | Testes por funcionalidade implementada; APK com automação mobile. Outras plataformas serão testadas posteriormente. |
| D11 | Avanço por palavra inteira | Remove a ambiguidade “letra a letra”; modo manual/automático será detalhado na entrega do leitor focado. |
| D12 | Comparação livre entre perspectivas | Não haverá classificação de interpretações, detecção de divergências nem escolha automática de uma interpretação correta nesta fase. |
| D13 | Importação de materiais de outros usuários | Prever vídeos e formatos extensíveis, com validação; implementação futura. |
| D14 | Materiais acessíveis pela passagem aberta | Vínculos locais explícitos e consultáveis nos dois sentidos, sem IA durante a navegação. |
| D15 | Legendas publicadas e automáticas separadas | Preservar origem da faixa e distinguir transcrição automática de tradução automática. |
| D16 | Ingestão online em etapa posterior | Não baixar/processar podcasts, vídeos ou artigos na primeira implementação do leitor. |
| D17 | Hub por professor | Selecionar professor e consultar seu perfil, links e todos os materiais disponíveis localmente, com contagens derivadas dos vínculos. |
| D18 | Hub e pesquisa por temas/princípios | Categorias como esperança e momentos difíceis permitem encontrar materiais e trechos; admitir vários assuntos por conteúdo. |
| D19 | Citações acompanhando a reprodução | Mostrar passagens citadas na posição atual e as próximas citações conhecidas, com navegação bidirecional e sem análise de IA em tempo real. |
| D20 | Sem identificação de participantes nesta fase | Acervo inicial de podcasts/vídeos com uma ou duas pessoas; associar professores por cadastro/fonte conhecida. Identificação, separação de vozes e atribuição de falas ficam para uma funcionalidade futura. |

Apple permanece objetivo posterior: preparar portabilidade para macOS/iOS sem prometê-la
como consequência automática do reaproveitamento de código.

## 3. Base inicial

| ID | Requisito confirmado | Detalhamento necessário |
| --- | --- | --- |
| B01 | Ler Bíblias em português brasileiro e alternar versões | Começar com BLIVRE e BPM; NVA adiada. Respeitar livros disponíveis, versificação e créditos. |
| B02 | Consultar dicionários gregos, hebraicos e aramaicos | Identificar fontes, idiomas das definições, cobertura e diferenças entre léxico, tradução e morfologia. |
| B03 | Adicionar novas Bíblias e novos dicionários | Proposta: importar pacotes documentados sem modificar o código do aplicativo. |
| B04 | Ter acesso a diferentes traduções/recursos das línguas bíblicas | Definir se inclui texto original, interlinear, transliteração, morfologia e comparação de glossas. |
| B05 | Operar localmente e com baixo consumo | Todos os arquivos necessários à base devem estar disponíveis após a preparação inicial. |
| B06 | Selecionar edição, cânon, livro e capítulo | Navegação principal do primeiro incremento; preservar a passagem ao trocar edição quando houver correspondência conhecida. |
| B07 | Consultar materiais pela passagem | Acesso “Materiais relacionados” integrado à leitura; mostrar os vínculos disponíveis, sem exigir abrir o grafo ou pesquisar manualmente. |

Primeiro incremento: leitura local, navegação bíblica e troca de edição/cânon no Fedora 44.
O leitor deve prever o acesso a materiais relacionados, com estado vazio quando não
houver vínculos locais. Isso não exige implementar agora ingestão ou importação geral.
Dicionários e leitura focada vêm em incrementos seguintes. Na T02, o usuário incluiu
busca textual offline, ajuste de fonte e retomada automática; backup foi adiado.
O [recorte documentado](primeiro-leitor.md) detalha os critérios da primeira entrega.

Critérios de aceitação propostos para a base:

- Primeiro no Fedora 44; depois no APK no A20: desconectar a rede, encerrar e reabrir o app;
  ler e consultar os recursos instalados sem requisições remotas necessárias.
- Abrir livros dos dois cânones e distinguir uma passagem ausente de um erro do app.
- Importar uma nova edição e um novo dicionário sem alterar código; rejeitar pacote
  inválido sem danificar a biblioteca e reimportar o mesmo pacote sem duplicação.
- Exibir edição, idioma e fonte de cada texto; indicar ausência de alinhamento lexical
  em vez de inventar correspondência entre palavras.
- Quando existirem vínculos preparados, abrir a passagem deve disponibilizar os
  materiais correspondentes; na ausência deles, mostrar estado vazio, sem consulta online.
- Validar backup/restauração, atualização de pacotes e interrupção durante importação
  caso esses recursos sejam incluídos na primeira entrega.
- Medir desempenho com corpus e aparelho definidos; metas numéricas ainda não aprovadas.

## 4. Evolução funcional confirmada

| ID | Funcionalidade | Comportamento esperado e pontos em aberto |
| --- | --- | --- |
| F01 | Leitura palavra a palavra em tela cheia | Avançar uma palavra inteira por vez, com ícone para traduções/significados. Modo manual/automático a detalhar na etapa dessa funcionalidade. |
| F02 | Materiais ligados à Bíblia | Cada vínculo identifica a parte X do arquivo Y que cita a passagem Z. A passagem aberta oferece acesso aos materiais e seus trechos correspondentes. |
| F03 | Ingestão multimídia | Podcasts, pregações, palestras, vídeos, livros e artigos; autores iniciais selecionados e possibilidade de adicionar outros. |
| F04 | Ingestão online de áudio e textos | Dos vídeos online, obter áudio no idioma original e legendas disponíveis; não baixar vídeo nessa rotina. Isso não impede futura importação local de vídeos de outros usuários. |
| F05 | Origem e posição | Preservar URL original, inclusive YouTube; abrir no tempo correspondente quando possível. Livro/artigo precisa de posição local verificável. |
| F06 | Contexto histórico e cultural | Relacionar hábitos, costumes, fatos e consequências históricas à leitura; permitir curiosidades, perguntas, dicas e imagens. |
| F07 | Inclusão pelo usuário | Importar arquivos/pacotes de outros usuários, inclusive vídeos; validar formato, versão, integridade e referências. Implementação futura, com contrato arquitetural definido agora. Skill de pesquisa na etapa de ingestão. |
| F08 | Impressão | Versões legíveis e bem formatadas de passagens, estudos e materiais, preservando referências. Definir seleções e formatos. |
| F09 | Grafo de conhecimento | Explorar relações entre passagens, autores, materiais, temas e outros conteúdos; mostrar ocorrências repetidas e respectivos contextos. |
| F10 | Temas e princípios | Hub pesquisável por palavras e assuntos como esperança, momentos difíceis, emoções, ansiedade, desejos, paz, amor, resiliência e alimentação; filtrar materiais e abrir trechos pertinentes. |
| F11 | Testemunhos | Acervo navegável de histórias de fé, com autoria e origem; regras para contribuições pessoais ainda pendentes. |
| F12 | Assistência de IA local | Buscar nos materiais locais, responder com evidências consultáveis e admitir quando não houver suporte suficiente. |
| F13 | Conteúdo pesquisado por IA | Sugerir relações com história, arqueologia, psicologia e neurociência; manter fontes. Não classificar as interpretações teológicas dos autores. |
| F14 | Professores | Hub por pessoa, com nome, identificadores, links e materiais locais; associação no nível do material a um ou dois professores conhecidos nesta fase, sem identificar participantes ou falantes por áudio/vídeo. |
| F15 | Passagens no player | Exibir citações vinculadas ao trecho atual e lista das próximas, ordenada pelo tempo; permitir abrir a passagem ou avançar até a citação. Painel lateral é sugestão de apresentação a adaptar ao dispositivo. |

Na seleção de legendas, separar **Publicadas** e **Automáticas**. Dentro das automáticas,
identificar transcrição automática e tradução automática. “Publicada” descreve a faixa
fornecida pelo canal, sem prometer revisão humana. Faixas importadas sem origem conhecida
devem indicar isso. Guardar idioma/proveniência; traduções não criam novas ocorrências da fala.

Livros e artigos baixados devem manter edição/versão, autoria e fonte, além do conteúdo
local necessário. Formatos de entrada, OCR e transcrição de áudio sem legenda são decisões futuras.

## 5. Citações e vínculos

Requisitos confirmados: reconhecer referência explícita e citação sem número;
preservar repetições úteis; utilizar o Codex na preparação dos materiais; começar
com aproximadamente cinco podcasts e alguns vídeos, avaliar e depois ampliar.

Contrato da relação: **trecho de uma versão de um material/arquivo → tipo de vínculo →
alvo bíblico com escopo de versículo, intervalo, capítulo ou livro**. O Codex preencherá
esses registros na futura preparação do acervo. A leitura consulta os registros existentes.

Esse contrato se estende a **professores/pessoas, associação ao material e temas/princípios**.
Todos têm identidade própria e relações explícitas,
consultáveis nos dois sentidos a partir do mesmo banco. Hubs, leitor, player e grafo
são diferentes formas de consultar a base; não mantêm catálogos independentes.
Identificação de participantes e associação de falantes aos trechos são extensões
futuras, dispensáveis para cadastrar materiais, vincular passagens e construir hubs.

Regras de modelagem:

- Uma ocorrência representa um trecho situado em uma versão do material, com tempo
  inicial/final ou posição textual e evidência literal.
- A mesma passagem citada em tempos diferentes gera ocorrências distintas, inclusive
  pelo mesmo autor. Reprocessar a mesma ocorrência não cria cópias artificiais.
- Uma ocorrência pode apontar para várias passagens. Distinguir citação explícita,
  provável paráfrase, alusão e associação temática.
- Guardar alternativas, método, versão do processamento e estado de revisão.
  Não tratar uma nota de confiança da IA como probabilidade calibrada.
- Ao selecionar um vínculo, abrir tanto a evidência no material quanto a passagem.
- Ao abrir uma passagem, consultar vínculos diretos e os de contexto do capítulo/livro.
  Mostrar a abrangência do vínculo; não fingir que uma citação do livro é do versículo exato.
- Uma única relação serve aos dois sentidos de navegação. Repetições aparecem como
  ocorrências distintas, mesmo que a interface agrupe por material.
- Associação de um professor ao material não significa que ele proferiu todas as
  falas. Nesta fase, os trechos pertencem ao material, sem identificação do falante.
- Temas podem classificar o material inteiro ou um trecho específico. A busca por
  tema pode encontrar o material por um trecho, mostrando esse motivo sem atribuir
  o assunto a todos os seus trechos ou professores.
- Quantidades por professor/tema contam materiais distintos disponíveis localmente;
  separar quantidade de materiais de quantidade de ocorrências.
- Revisões manuais devem sobreviver ao reprocessamento; conflitos precisam aparecer.
- Avaliar acertos, falsos vínculos e citações perdidas em uma amostra anotada,
  incluindo casos sem correspondência e falas que misturam passagens.

Pipeline proposto e exemplo do podcast: [pesquisa de arquitetura](pesquisa-arquitetura.md#4-citações-sem-referência-direta).
Entidades, exemplo JSON e regras de consulta/importação: [contrato de relações](relacoes-e-importacao.md).
Identificação dos números e correspondência entre edições:
[referências e versificação](referencias-e-versificacao.md).

Critérios para as futuras entregas de hubs e player:

- Um podcast associado a dois professores conhecidos aparece no hub de ambos; duas
  faixas/versões do mesmo material não dobram sua contagem.
- Um professor apenas citado por outra pessoa não passa a ser autor/participante do podcast.
- Buscar “esperança” pode encontrar materiais classificados nesse tema e ocorrências
  textuais; deixar claro o trecho que motivou o resultado. A falta de classificação
  não significa que o material não trate do assunto.
- Um trecho com dois temas aparece em ambos os hubs, sem duplicar o material nos
  resultados combinados; o inverso permite descobrir os assuntos a partir do material.
- O player mostra todas as passagens de uma ocorrência e preserva citações repetidas;
  avançar, retroceder ou retomar recalcula a lista atual/próxima corretamente.
- Tudo funciona offline com os metadados e arquivos instalados. Catálogo ou vínculo
  conhecido sem arquivo local não deve ser apresentado como conteúdo disponível offline.

Esses critérios pertencem à etapa de materiais; não ampliam a primeira entrega do leitor.

## 6. Mapas — etapa posterior

- Localizações, coordenadas, imagens quando disponíveis, rotas e linha do tempo
  relacionados ao texto; interações e eventos conforme o avanço da leitura.
- Pesquisa online durante a preparação do acervo; uso local dos dados já preparados.
  Uma nova pesquisa online durante a leitura seria opcional e indisponível sem conexão.
- JSON pode servir para intercâmbio; decidir o armazenamento local junto à arquitetura.
- Identificar lugares de forma estável, com nomes alternativos, fonte, período e
  incerteza. Não fundir locais apenas porque têm o mesmo nome ou coordenada aproximada.
- Coordenadas não bastam para um mapa offline: planejar também mapas-base, imagens,
  recortes regionais, tamanho dos pacotes e condições de distribuição.
- A referência “Paul traveling” precisa de um link antes de ser estudada.

## 7. Qualidade e limites

Confirmado: interface simples, baixo consumo de bateria, armazenamento eficiente,
funcionamento offline e arquitetura extensível.

Propostas de engenharia a aprovar:

- Separar biblioteca instalada e dados pessoais; permitir backup local e restauração.
- Preprocessar e indexar acervo fora do celular quando possível; carregar capítulos
  e trechos necessários, em vez de toda a biblioteca.
- Não executar IA, simulação do grafo, varreduras ou animações contínuas em repouso.
- Texto original preservado; normalização apenas nos índices. Suporte a Unicode,
  escrita da direita para a esquerda e diacríticos nos recursos linguísticos.
- Acessibilidade por teclado, leitores de tela, contraste e ajuste de tipografia.
- Conteúdo contextual identifica fonte, autoria e proveniência, sem classificar perspectivas.
  Conexões históricas ou científicas propostas não se tornam fatos por terem sido geradas por IA.
- Preparação online e uso offline são fluxos distintos. Links externos não impedem
  consulta local; nenhuma API é necessária para abrir material já instalado.

## 8. Decisões em aberto e ordem de conversa

| Rodada | Decisões |
| --- | --- |
| Próxima | Pesquisa de projetos abertos e preparação do incremento de leitura no Fedora 44, com a stack já escolhida. |
| Acervo inicial | Preparar snapshots das edições selecionadas e seus mapeamentos; escolher fontes e cobertura dos três idiomas dos dicionários. |
| Testes durante desenvolvimento | Android/WebView do A20 quando chegar a etapa mobile; medir desempenho por funcionalidade. Windows e demais sistemas posteriormente. |
| Ingestão futura | Autores e links, formatos, revisão dos vínculos, qualidade de áudio, conversão opcional de vídeos importados e limites dos pacotes. |
| Uso e distribuição | Notas pessoais, favoritos, backup entre dispositivos, licença do código e forma de compartilhar pacotes. Sem sincronização remota presumida. |
| Etapas futuras | Ordem entre hubs de professores/temas, player, impressão, testemunhos e grafo; identificação de participantes por ferramentas de IA, mapas, modelos locais e identificação/link da “AI Jev”. |

O checklist único de execução fica no [plano de implementação](plano-implementacao.md).
As instruções de acompanhamento permanecem no [AGENTS.md](../AGENTS.md).
