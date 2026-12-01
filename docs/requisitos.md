# Requisitos — The Bible System

**Escopo vigente desde 30/11/2026.** Materiais abre uma pasta do PC para assistir a uma gravação e exportar cortes verticais legendados durante a reprodução. Baixar mídia oferece vídeo ou somente áudio, com as faixas VTT disponíveis. A categorização por IA, a consulta por JSON e os vínculos de materiais descritos no histórico saíram do aplicativo. Ver [player e cortes](cortes-verticais.md).

Atualizado em 13/11/2026. O escopo atual prioriza encontrar conteúdos dos materiais
e consultar suas fontes a partir de passagens, palavras e professores.
A revisão substitui as prioridades anteriores; o [plano](plano-implementacao.md)
registra a sequência e [decisões de escopo](decisoes-de-escopo.md) registra o motivo.
Uma tarefa planejada não autoriza sua execução automaticamente.

## 1. Propósito e base disponível

Ajudar a estudar a Bíblia e compreender a graça de Deus e de Jesus por meio de
conteúdos consultáveis, com autoria, origem e trecho verificáveis. O aplicativo
funciona offline depois da preparação inicial do acervo.

O leitor existente tem BLIVRE, navegação por edição/cânon/livro/capítulo, pesquisa
textual, ajuste de fonte e retomada. A área de estudo permite organizar Bíblias,
materiais e contextos em abas e painéis redimensionáveis. “Materiais relacionados”
consulta os vínculos instalados e mostra estado vazio quando eles não existem. Os perfis protestante e católico são
admitidos pelo modelo; BLIVRE não oferece os sete livros adicionais do perfil
católico. Não completar um perfil misturando traduções. Uma edição consolidada com
essa cobertura será avaliada na T13, após o fluxo de consulta dos materiais.

Ver [acervo atual](acervo-inicial.md), [relações e importação](relacoes-e-importacao.md),
[categorização dos materiais](categorizacao-materiais.md),
[referências](referencias-e-versificacao.md), [arquitetura](pesquisas/pesquisa-arquitetura.md) e
[DESIGN.md](../DESIGN.md).

## 2. Decisões confirmadas

| ID | Decisão | Consequência |
| --- | --- | --- |
| D01 | Aplicativo instalável em Windows e Linux | Manter a stack portátil e verificar cada plataforma antes de afirmar suporte validado. |
| D02 | Preparação inicial com internet, uso posterior offline | Leitura, busca e reprodução dos arquivos instalados dispensam conta, CDN, API ou modelo remoto. |
| D03 | APK Android no MVP | Implementação e validação mobile são a última etapa da sequência atual. |
| D04 | Galaxy A20 como referência mínima | Medir recursos no aparelho real ao final, sem substituir por emulador ou teste de navegador. |
| D05 | Cânones protestante e católico no modelo | Edição, cobertura e versificação são distintas; conteúdo indisponível deve ser identificado. |
| D06 | Priorizar edições bíblicas consolidadas depois do núcleo de materiais | BLIVRE fica como base atual; pesquisar King James e outras opções na T13, confirmando idioma e edição exata. |
| D07 | Manter leitura palavra a palavra após o núcleo | Avançar palavras inteiras do texto bíblico, com contexto e referência. |
| D08 | Pesquisar referências antes de implementar cada etapa | Reutilizar conceitos e dados apenas com origem e compatibilidade verificadas. |
| D09 | Tauri 2, React, TypeScript, Vite e SQLite | Aplicativo modular; Rust na integração nativa. |
| D10 | Fedora 44 durante a implementação; dispositivos móveis por último | Os testes automatizados e manuais no PC continuam por funcionalidade. |
| D11 | Uma palavra inteira por avanço | Modo manual/automático, velocidade e controles serão confirmados na T07. |
| D12 | Comparação livre de perspectivas | Não classificar interpretações, detectar divergências teológicas ou escolher uma interpretação correta. |
| D13 | Importação e compartilhamento de materiais | Incluir vídeos e indicar o espaço adicional ocupado. |
| D14 | Materiais acessíveis pela passagem aberta | Relações explícitas nos dois sentidos, sem IA ao navegar. |
| D15 | Legendas publicadas e automáticas separadas | Preservar idioma, origem e natureza da faixa. |
| D16 | Preparação dos materiais como próxima prioridade | T08 pesquisa e prepara um piloto, sem antecipar implementação das demais tarefas nesta revisão. |
| D17 | Hub por professor | Perfil, links e materiais disponíveis localmente, com contagens derivadas. |
| D18 | Assuntos retirados em 13/11/2026 | Não gerar classificação temática, aliases ou vínculos de Assuntos. Preservar busca textual, professores e referências bíblicas. |
| D19 | Passagens acompanhando a reprodução | Citações atuais/próximas já registradas, com navegação bidirecional. |
| D20 | Sem identificar participantes por voz nesta fase | Associar professores por cadastro/metadados; vínculo com o material não atribui falas. |
| D21 | VTT como fonte textual principal das pregações | Resolver leitura, transcrição sincronizada e evidências a partir da mesma faixa versionada, sem copiar falas por resultado. |
| D22 | Categorização pela transcrição inteira em uma solicitação à IA | Sem detectores de citações em Python nem divisão da análise em blocos; manter validação estrutural e proveniência. |
| D23 | Contextos contínuos orientados à aprendizagem | Preservar explicações, aplicações, relatos/testemunhos e passagens internas, sem duração máxima arbitrária, com marcações para navegar. |
| D24 | Todos como filtro inicial, explicações primeiro | Agrupar por material e contexto; oferecer filtros de menções breves, relatos/testemunhos e relacionados, sem filtro próprio de leituras bíblicas. |
| D25 | Relacionados sustentados pela transcrição | Admitir apoios, endereços inferidos e candidatas identificadas; não adicionar passagens externas sugeridas pela IA nem tratar alternativas como citações confirmadas. |
| D26 | Feedback pessoal e opcional sobre referências | Aprovar ou indicar correspondência incorreta por vínculo/alvo, com revisão/desfazer; preservar dados pessoais offline sem alterar fonte ou revisão global. |
| D27 | Área de estudo organizável | Adicionar, mover, fechar, dividir e redimensionar painéis/abas; manter a mídia visível durante a consulta, com fala dentro do player e disposição persistida. |

## 3. Núcleo de consulta de materiais

| ID | Recurso | Comportamento esperado |
| --- | --- | --- |
| B01 | Bíblia como ponto de acesso | Ler BLIVRE e abrir materiais vinculados à passagem, respeitando cobertura e versificação. |
| B03 | Novas versões bíblicas após a consulta de materiais | Preparar pacotes com fonte, créditos e referências conferidas na T13. |
| B05 | Operação local com baixo consumo | Consultar por capítulo, página de busca ou vizinhança temporal; não carregar o acervo inteiro na memória. |
| B06 | Seleção de passagem | Edição, cânon, livro e capítulo, preservando a referência somente quando houver correspondência conhecida. |
| B07 | Materiais relacionados | Mostrar fontes, trechos e posições; ausência de vínculos produz estado vazio verdadeiro. |
| F01 | Leitura focada | Tela cheia, avanço/retorno por palavra inteira e acesso aos materiais da passagem. |
| F02 | Relações entre materiais e Bíblia | Trecho de um arquivo/versionamento → tipo de vínculo → alvo bíblico. |
| F03 | Acervo multimídia | Podcasts, pregações, palestras, vídeos, livros e artigos com autoria e proveniência. |
| F04 | Preparação online | Áudio e legendas como opção econômica; vídeo completo opcional, com tamanho e custo de armazenamento informados. |
| F05 | Origem e posição | Preservar URL, edição e tempo/página/localizador verificável para abrir a evidência. |
| F06 | Conteúdos contextuais | Incluir contexto e testemunhos como materiais pesquisáveis quando selecionados para o acervo. |
| F07 | Entrada e compartilhamento | Importar/exportar arquivos e pacotes, incluindo vídeo, com detecção, validação e transação. |
| F09 | Navegação pelas relações | Consultar vínculos existentes; eventual grafo apresenta as mesmas relações, sem inventar transitividade. |
| F10 | Retirado do escopo em 13/11/2026 | A categorização e o hub de Assuntos foram removidos por solicitação do usuário. |
| F14 | Professores | Hub por pessoa cadastrada, sem atribuição de falas por reconhecimento de voz. |
| F15 | Player | Áudio/vídeo local, legendas, passagem atual e próximas citações; avançar/retornar recalcula o contexto. |
| F16 | Contextos de aprendizagem | Consultar a fala contínua completa, passagens principais/de apoio e relatos/testemunhos com navegação interna e transcrição sincronizada. |
| F17 | Conferência pessoal de referências | Ação discreta e opcional para registrar/rever feedback local por vínculo, sem interromper a leitura ou avaliar a teologia. |
| F18 | Navegação pelo acervo | Mostrar uma entrada por fonte completa, mesmo quando houver áudio, vídeo ou mais de uma revisão. Ao selecionar o material, listar seus contextos de aprendizagem. |

A pesquisa inicial dos materiais é textual indexada em metadados e textos/transcrições.
A obtenção online é uma feature do aplicativo desde a integração da T14 em
13/11/2026, com transcrições restritas a pt-BR. Preparação por Codex e sugestões
de vínculos continuam separadas da consulta offline. Não executar IA ao abrir uma passagem ou reproduzir.

Vídeo é opcional e ocupa mais espaço que a alternativa de áudio. O usuário escolhe
o arquivo de vídeo quando quiser assisti-lo offline. Manter áudio/vídeo em arquivos,
com metadados e vínculos no SQLite. Definir formatos/codecs na etapa correspondente;
não converter nem descartar originais silenciosamente. Áudio e vídeo da mesma obra
não duplicam contagens de materiais, nem compartilham tempos se as edições tiverem cortes.

## 4. Vínculos, proveniência e pesquisa

Começar com aproximadamente cinco podcasts e alguns vídeos, com uma ou duas pessoas
por material, selecionadas por dados conhecidos. Reconhecer referências explícitas e
citações indiretas na preparação, com revisão e evidência antes da disponibilização.

- Cada ocorrência identifica versão, arquivo, trecho e alvo bíblico com versificação.
- Repetições legítimas são ocorrências distintas; reimportar o mesmo registro é idempotente.
- Um trecho pode citar várias passagens. Distinguir citação explícita, paráfrase,
  alusão, sem classificações teológicas.
- Preservar alternativas, ambiguidades, método de processamento e revisões manuais.
- A consulta inversa usa os mesmos registros, sem duplicar relações.
- Professor associado ao material não significa autor de cada fala.
- Contagens são de materiais distintos disponíveis localmente; arquivos, versões,
  papéis e ocorrências não multiplicam a obra.
- Um resultado deve revelar por que foi encontrado: palavra no texto, professor
  ou citação vinculada, com evidência original acessível.
- Baixa confiança continua pendente. Fontes recuperadas reduzem erros, mas não garantem
  a correção de sugestões geradas por IA.
- Candidatas podem aparecer em Relacionados, identificadas como possibilidades.
  Preservar a referência pronunciada e o endereço inferido separadamente, sem exigir
  conferência do áudio nem corrigir a transcrição silenciosamente.
- Os contextos completos incluem relatos pessoais e referências internas pertinentes;
  a consulta por uma passagem de apoio encontra o contexto sem duplicar a fala.
- Nomes sem conteúdo bíblico relevante não criam vínculo, como uma brincadeira
  com o nome Daniel. Relatos sem alvo bíblico continuam pesquisáveis por palavras e material.

Entidades, exemplos e regras estão no [contrato](relacoes-e-importacao.md). Sistemas
de numeração e equivalência entre edições seguem [referências](referencias-e-versificacao.md).

## 5. Critérios de aceitação e sequência

- Buscar por palavra, passagem e professor; abrir o trecho no arquivo e
  voltar à Bíblia, sem perder a proveniência ou inventar vínculos ausentes.
- Navegar do mesmo material pelos hubs de dois professores sem duplicar sua contagem.
- Preservar todas as citações de um trecho e as repetições durante a reprodução.
- Ler e acompanhar a fala a partir da mesma faixa VTT, mantendo contexto contínuo,
  marcações de relatos/testemunhos e acesso por passagens principais e de apoio.
- Iniciar em Todos com explicações primeiro; agrupar resultados compartilhados e
  distinguir referências inferidas, de apoio e candidatas sem duplicar conteúdo.
- Preservar feedback pessoal por vínculo/alvo ao reimportar ou reprocessar, sem
  transferir aprovação a uma evidência diferente nem alterar a fonte compartilhada.
- Encerrar/reabrir sem rede e consultar os metadados, textos e mídias instalados.
- Importar/reimportar pacotes, incluindo vídeos; rejeitar corrupção, conflito ou falta
  de espaço sem danificar a biblioteca anterior. Trabalho pesado deve ser cancelável.
- Testar por incremento no Tauri Fedora; registrar corpus e medições reais.
- Depois de T08–T11: adicionar versões bíblicas consolidadas (T13), implementar leitura
  palavra a palavra (T07) e realizar por último a validação mobile no A20 (T05).

Autores, links, formatos do piloto, regras de contribuição e detalhes da leitura
focada ainda serão confirmados nas tarefas correspondentes. Mapas, assistente local,
impressão e identificação de participantes não integram a sequência atual.
