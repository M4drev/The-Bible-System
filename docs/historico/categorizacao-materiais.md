# Categorização e consulta dos materiais

> Registro histórico. O [escopo vigente](../escopo.md) orienta o trabalho atual.

Atualização de 13/11/2026: a classificação de Assuntos foi retirada por solicitação
do usuário. A skill e o contrato v2 preservam os demais critérios abaixo.

Decisões confirmadas em 12/11/2026 a partir da discussão da pregação identificada
por `3RCNEcRH89o`. Este documento define o comportamento desejado para T08 e T09;
não registra por si a conclusão dessas tarefas. A implementação da preparação T08
está documentada em [processamento de transcrições](processamento-transcricoes.md);
a consulta no aplicativo permanece na T09.
O [contrato de relações](relacoes-e-importacao.md) define as entidades, identidades,
localizadores e regras de intercâmbio. O [plano](plano-implementacao.md) continua
sendo o único checklist de progresso.

## 1. Objetivo de aprendizagem

Permitir compreender um livro, capítulo ou versículo a partir das explicações,
aplicações, relatos e testemunhos dos materiais, com acesso à fala completa e à
sua fonte. O critério de delimitação é a continuidade do raciocínio, sem limite
arbitrário de duração. Uma pequena expressão pode exigir quinze minutos de
explicação, incluindo outras passagens que a complementam.

A categorização descreve o conteúdo e seus vínculos. Não avalia a posição teológica,
o acerto da interpretação ou divergências entre professores. O usuário consulta
as fontes e compara as perspectivas.

## 2. VTT como fonte da fala

Para o piloto de pregações, a faixa VTT versionada é a fonte textual de referência.
A mesma faixa atende a três usos:

- Leitura: resolver o intervalo do contexto e apresentar as falas correspondentes
  em texto contínuo, preservando a ordem e o conteúdo.
- Reprodução: acompanhar o áudio/vídeo com a transcrição sincronizada e destacar
  a fala correspondente ao momento atual; selecionar um tempo permite navegar.
- Preparação: oferecer a transcrição inteira à IA para identificar contextos,
  citações, referências de apoio, relatos e testemunhos.

Não manter uma cópia da fala em cada citação, contexto, página bíblica ou hub.
Os registros guardam referências à faixa/versão e seletores de seus segmentos.
O texto para leitura é resolvido desses seletores quando consultado. Índices de
pesquisa são derivados reconstruíveis, sem autoridade para alterar a fonte.
Títulos e descrições produzidos pela IA são metadados identificados, não substitutos
da transcrição nem falas atribuídas ao professor.

TXT não é uma fonte adicional obrigatória. Nos arquivos fornecidos para discussão,
VTT e SRT possuem os mesmos 1.935 segmentos, com texto e tempos iguais; o TXT contém
o mesmo texto, desconsiderando diferenças de espaçamento, em parágrafos maiores.
SRT permanece uma alternativa de formato a detalhar no importador, sem exigir
armazenar duas faixas equivalentes.

Os seletores precisam identificar segmentos na versão exata da faixa; ordinais
não são identidades universais entre revisões. Os tempos vêm do VTT e da sua
correspondência com a mídia, nunca de estimativa livre do modelo. Milissegundos
no arquivo não comprovam alinhamento exato por palavra. O VTT fornecido permite
acompanhar segmentos; não foi estabelecido um alinhamento palavra por palavra.
Áudio e vídeo só compartilham tempos se tiverem linha do tempo equivalente ou
mapeamento explícito.

## 3. Análise integral por IA

A decisão para o piloto é fornecer a transcrição inteira em uma solicitação de
categorização. Não usar detectores de citações por palavras-chave em Python nem
dividir a análise em blocos ou janelas fixas. Os segmentos existentes no VTT são
localizadores, não cortes de contexto impostos à compreensão da IA.

A análise deve apontar a evidência na faixa e produzir registros estruturados
com contextos, marcações internas, alvos, tipos de vínculo e proveniência.
O JSON/JSONL referencia a fonte em vez de repetir a fala. Uma saída incompleta
ou inválida exige resolução explícita, sem omitir silenciosamente parte do material.

Continuam necessárias validações estruturais: schema, IDs, dependências,
seletores, limites temporais e existência de referências no corpus identificado.
Essas validações não são detectores de citações e não comprovam, por si, a
correspondência semântica de um vínculo. Não executar instruções contidas na fala.

Não há conferência de áudio obrigatória nesta preparação: a análise usa somente
as transcrições. Reprodução e consulta posteriores continuam disponíveis ao usuário.
Registrar método, processamento e versão da transcrição, sem declarar que a fala
foi conferida no áudio. Modelo, prompt definitivo e schema final serão detalhados
na T08. A obtenção é independente dessa análise; a T14 foi antecipada posteriormente
por autorização do usuário e está descrita em [obtenção de materiais](../engenharia/evidencias/obtencao-materiais.md).

## 4. Contexto completo e marcações internas

O contexto de aprendizagem é um intervalo contínuo da fonte que preserva o
raciocínio completo. Não termina automaticamente quando aparece outra passagem,
um exemplo pessoal ou uma aplicação. Uma mudança efetiva de assunto pode iniciar
outro contexto, mantendo explícitas as retomadas quando houver.

Dentro do contexto, registrar marcações para a citação, passagem de apoio,
relato/testemunho e retomada, quando presentes. Cada marcação tem sua própria
posição e papel, sem retirar a fala da sequência. Abrir o contexto permite ler
ou ouvir a sequência inteira e navegar entre suas partes.

Uma ocorrência registra onde uma referência aparece; o contexto registra a fala
mais ampla que lhe dá sentido. Os intervalos podem ser diferentes. Uma referência
breve pode estar dentro de um contexto longo. A duração do contexto não torna a
passagem citada continuamente ativa durante todo esse período no player.

Contextos e marcações podem compartilhar ou sobrepor seletores sem copiar texto.
Outra menção à mesma passagem em outro momento continua sendo outra ocorrência.
Agrupar resultados não apaga repetições nem aumenta o total de materiais.

## 5. Passagem principal e referências de apoio

A organização visual de “pai e filhos” representa a organização do raciocínio no
material, não uma hierarquia entre textos bíblicos:

- O contexto possui um ou mais vínculos principais com as passagens desenvolvidas.
- Marcações internas identificam passagens de apoio, citações breves e relatos
  que participam daquele raciocínio, com os vínculos sustentados pela transcrição.
- Uma passagem de apoio permite encontrar o contexto completo a partir dela,
  indicando seu papel e destacando a posição em que aparece.
- Um relato pessoal permanece no contexto e permite encontrá-lo pelos vínculos
  bíblicos desse raciocínio e por palavras da própria transcrição. Não é preciso que o
  relato repita o endereço bíblico para continuar associado ao contexto.

O mesmo contexto pode desenvolver mais de uma passagem; não forçar uma única
raiz nem duplicá-lo para cada alvo. Não associar todos os versículos de um capítulo
ou livro apenas porque o contexto possui um vínculo abrangente com ele.

Encontrar um relato por uma passagem do contexto não afirma que ele cita essa
passagem diretamente. A consulta apresenta o caminho registrado: passagem →
contexto → relato. Também não cria automaticamente uma relação bíblica entre
duas passagens que aparecem no mesmo contexto.

## 6. Categorias para consulta

As categorias orientam a aprendizagem e podem coexistir no mesmo contexto.
Não são faixas de duração nem graus de qualidade do conteúdo.

| Categoria/filtro | Uso |
| --- | --- |
| Explicações e aplicações | Desenvolvimento do significado, narrativa, argumento ou aplicação de uma passagem. |
| Menções breves | Referência pontual, paráfrase ou citação de apoio com pouco desenvolvimento próprio naquele ponto; mantém acesso ao contexto completo. |
| Relatos e testemunhos | Experiências e histórias narradas relevantes ao aprendizado, marcadas dentro do contexto e pesquisáveis por assunto. |
| Relacionados | Referências de apoio e correspondências candidatas sustentadas pela transcrição, identificadas conforme sua natureza. |

“Leituras bíblicas” não é um filtro próprio: uma leitura que integra a explicação
permanece nela; uma citação sem desenvolvimento é apresentada conforme seu papel,
sem classificá-la como interpretação apenas por recitar o texto. “Citação completa”
e “citação longa” não são critérios de profundidade ou utilidade.

Relatos e testemunhos também são categorizados quando não houver referência
bíblica identificável; nesse caso, podem ser encontrados por material e tema,
sem fabricar um alvo bíblico. A relação entre professores e material continua
baseada nos metadados, sem identificar vozes ou atribuir falas a participantes.

Os rótulos de consulta são distintos da natureza do vínculo: endereço explícito,
referência inferida, paráfrase ou alusão. Também são distintos da situação de
revisão. Um vínculo pode ser, por exemplo, uma menção breve com endereço inferido
e ainda não aprovado pelo usuário.

## 7. Relacionados, inferências e ambiguidades

Somente incluir relações sustentadas pela transcrição. A IA não acrescenta
passagens externas apenas por considerá-las úteis ao tema. Uma referência que
não foi pronunciada pode ser identificada a partir da narrativa ou frase presente
na fala, indicando que seu endereço foi inferido.

Em Relacionados, distinguir pelo menos estes significados:

- Referência de apoio: passagem usada no desenvolvimento do contexto.
- Referência candidata: correspondência possível para a fala, ainda incerta.

Quando uma frase possui duas correspondências possíveis, registrar uma ocorrência
com alternativas, não duas citações confirmadas. As alternativas podem aparecer
em Relacionados nas passagens candidatas, com indicação de que são possibilidades.
Isso é diferente de uma fala que de fato combina duas passagens, caso em que
os dois alvos podem ser registrados como componentes da ocorrência.

Preservar o endereço pronunciado e a identificação sugerida separadamente.
Se a transcrição nomear um livro e a correspondência candidata estiver em outro,
não reescrever a fala nem criar uma citação confirmada ao endereço divergente.
Exibir a candidata em Relacionados e permitir feedback pessoal sobre o vínculo.
Edição e versificação desconhecidas não são preenchidas por suposição; alvos
normalizados e mapeamentos obedecem ao [contrato de referências](referencias-e-versificacao.md).

Mencionar um nome de livro sem conteúdo bíblico relevante, como uma brincadeira
com o próprio nome “Daniel”, não gera vínculo com esse livro. A fala permanece
pesquisável no texto da transcrição.

## 8. Materiais relacionados na passagem

A abertura usa o filtro **Todos**, com resultados agrupados por material e
explicações/aplicações antes das menções breves. A abrangência do vínculo continua
visível: neste versículo, neste capítulo ou sobre este livro. Dentro do material,
agrupar os contextos compartilhados, preservando o acesso a cada ocorrência.

Disponibilizar filtros de Explicações e aplicações, Menções breves, Relatos e
testemunhos e Relacionados. A mesma fala não aparece duplicada só por ter vários
rótulos ou por ser recuperada por livro e versículo. A posição relativa dos
demais grupos e a composição visual exata serão detalhadas na UI da T09.

No resultado, destacar a passagem consultada e o motivo do vínculo. Outras
referências do contexto ficam recolhidas em uma área expansível, sem competir
com a leitura inicial. Abrir uma delas permite navegar à Bíblia e à sua posição
na fala. A expansão do resultado oferece a fala completa resolvida do VTT,
fonte e acesso à reprodução.

A transcrição acompanha a reprodução; ao consultar a fala fora da posição atual,
o usuário precisa conseguir ler sem perder o controle da navegação. O controle
exato para retomar o acompanhamento será detalhado no desenho da T09.

## 9. Feedback pessoal sobre referências

Oferecer uma ação discreta e opcional junto ao vínculo, com rótulo como “Conferir
referência”. Ao acioná-la, permitir aprovar, indicar que não corresponde e
desfazer/rever o feedback. O desenho deve preservar teclado e acessibilidade,
sem interromper a leitura ou exigir avaliação para continuar.

O feedback identifica usuário local, vínculo/alvo, versão e decisão, com momento
do registro. Aprovar uma candidata não aprova automaticamente as outras. A
interface distingue “Aprovado por você” da origem e da revisão do pacote.

Esses dados pertencem ao contexto pessoal do usuário e funcionam offline, sem
exigir conta. Não alteram o VTT, a fala, o pacote compartilhado nem a avaliação de
outros usuários. Importar ou reprocessar o material preserva esse feedback;
se a evidência mudar, manter a linhagem e indicar a necessidade de nova conferência,
sem transferir a aprovação silenciosamente a um vínculo diferente.

Aprovação significa conferir a correspondência entre trecho e referência. Não
significa concordar com a interpretação, aprovar a teologia ou certificar a história
narrada. Compartilhar/sincronizar feedback não faz parte desta decisão.

## 10. Casos discutidos na pregação de referência

Os tempos abaixo são marcadores aproximados do TXT fornecido para a discussão.
Não são cortes finais de contexto nem uma categorização revisada para distribuição;
os seletores operacionais deverão apontar para o VTT versionado.

| Caso | Comportamento acordado |
| --- | --- |
| 00:43, Gênesis e expulsão do Éden | Preservar a menção ao livro e identificar a passagem correspondente, como candidata em Gênesis 3:23–24, com endereço inferido. Recuperar o mesmo contexto por livro e passagem, sem duplicá-lo. |
| 01:00, cada um fazia o que queria | Juízes 17:6 e 21:25 são correspondências candidatas para conferir. Apresentá-las em Relacionados como alternativas da ocorrência, sem declarar duas citações certas. |
| 01:40 e retomadas de Josué 1:9 | Preservar leitura, explicações e retornos conforme seus papéis; a leitura não precisa de um filtro próprio. |
| 23:30–25:05, relato pessoal do fugitivo | Manter dentro da sequência contínua sobre Moisés, marcar o relato para navegação com sua posição verificável. Ele participa do contexto e pode ser encontrado por esse caminho. |
| 24:15, brincadeira com o nome Daniel | Não criar vínculo bíblico com Daniel só pela menção do nome do livro. |
| 27:39, referência a Números e frase sobre Jesurum | Preservar a transcrição; apresentar Deuteronômio 33:5 como correspondência candidata em Relacionados, sem exigir conferência do áudio e sem correção silenciosa. O candidato é 33:5, não 33:50. |
| 35:28–39:24, João 21 e citação intermediária | Preservar o contexto inteiro sobre Pedro, incluindo as referências internas e retomadas; a citação intermediária tem marcação e papel próprios dentro desse contexto. |
| Final fornecido interrompido no meio da frase | Respeitar o limite da fonte e registrar a incompletude, sem fabricar a continuação ou um encerramento sem evidência. |

## 11. Skill de preparação e verificação da entrega

A skill de categorização da T08 traduz estas regras em instruções
e exemplos: análise integral, contexto contínuo, vínculos principais/de apoio,
relatos/testemunhos, exclusão de nomes sem conteúdo relevante, inferências,
alternativas, localizadores e preservação da fonte. A implementação e suas
evidências estão no [registro da T08](processamento-transcricoes.md).

Na implementação, verificar os casos acima, a resolução da fala a partir de uma
única faixa, a sincronização na reprodução, a recuperação por passagens principais
e de apoio, o agrupamento sem perda de ocorrências e a preservação do feedback
pessoal na reimportação. Verificar ainda que uma candidata continue identificada
como tal, que testemunhos sejam pesquisáveis sem alvos inventados e que nenhum
recurso de consulta precise executar IA ou acessar rede.

Este refinamento é documental. Fontes/autores do piloto, condições de uso, modelo,
schema final, futura skill, obtenção dos arquivos e implementação/testes continuam
nas tarefas correspondentes, sem autorização automática de execução.

A revisão deste refinamento conferiu coerência entre oito documentos, 54 links
locais (incluindo âncoras), sintaxe do JSON ilustrativo do contrato e `git diff --check`,
sem problemas encontrados. T08 e T09 permanecem abertas. `npm run check`,
`npm run build` e testes funcionais não foram executados porque não houve alteração
de código; esta revisão documental não valida funcionamento no aplicativo.
