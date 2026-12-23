# Área de estudo — operação de intuitividade da T09

> Registro histórico. O [escopo vigente](../escopo.md) orienta o trabalho atual.

Atualização de 13/11/2026: Assuntos foi removido da skill e do aplicativo, e o
conteúdo de `tests/pastor-daniel-arquivos` foi apagado a pedido do usuário.
As execuções, contagens e referências ao piloto abaixo são registros históricos.
O contrato ativo é v2; ver [simplificação e verificações](simplificacao-assuntos.md).

Em 13/11/2026, após testar o piloto e confirmar que o texto acompanha o áudio,
o usuário solicitou substituir a navegação empilhada por um espaço organizável.
Autorizou aplicar o novo [DESIGN.md](../../DESIGN.md), preservar as funcionalidades
e escolher a composição sem novas perguntas. A entrega pertence à T09; não inicia
importação geral, novas edições ou novas etapas do plano.

## Decisões e uso

A área começa com Bíblia e Materiais lado a lado. Cada painel contém abas, como
nas referências de Xiphos e Obsidian fornecidas pelo usuário. **＋ Bíblia** e
**＋ Materiais** adicionam abas ao painel em foco; cada Bíblia mantém sua própria
passagem. A edição disponível continua sendo BLIVRE.

Arrastar uma aba para o centro de outro painel a transfere como aba; arrastar para
uma borda cria uma divisão à esquerda, direita, acima ou abaixo. O menu **⋯**
oferece adição, divisão e transferência entre painéis. As divisórias respondem
a mouse e teclado: setas ajustam, Home/End atingem os limites e Enter equilibra.
**□** amplia o painel e restaura as divisões; **×** fecha a aba, recolhendo painéis
vazios. F6 alterna painéis; setas navegam as abas.

A disposição, a aba ativa de cada painel, o tema e as passagens são preferências
locais. São validadas ao reabrir; dados inválidos retornam à disposição inicial.
Não são salvos textos do VTT nem URLs efêmeras de mídia nessa preferência. O limite
é oito painéis e 24 abas. Abaixo de 52 rem, o painel em foco ocupa a área disponível;
o seletor superior alterna os painéis. Em 380 px, as ações de adicionar/dividir
ficam no menu **⋯**, liberando espaço para o conteúdo. Isso conserva a organização
do desktop e todas as ações de organização.

**Abrir contexto** cria/foca uma aba dedicada. **Comparar ao lado** cria outro
painel, permitindo comparar contextos e revisões. A Bíblia mantém as visualizações
Leitura e Materiais relacionados em destinos próprios, com rolagem preservada,
e o contexto pode abrir o endereço sugerido na Bíblia sem descartar sua aba.

O áudio disponível é preparado ao abrir o contexto, sem iniciar som. **Vídeo**
alterna o arquivo conservando o tempo e a reprodução; **CC** controla a fala dentro
da área de mídia. A mídia tem espaço próprio, separado da rolagem de Visão geral,
Passagens, Transcrição, Marcações e Fonte. A divisão interna também é
ajustável; em espaços menores, mídia e informações ocupam regiões acima/abaixo.

Mover, dividir, redimensionar e trocar o tema conserva o elemento de mídia. Uma
aba em reprodução continua ao consultar outra aba; o rodapé oferece retorno ao
player. Abas ocultas e pausadas liberam o transporte local. Fechar ou trocar a
mídia revoga a URL. A reabertura prepara o áudio, mantendo o som pausado.

Busca textual, filtros, hubs de professores/assuntos, fontes, candidatas, alternativas,
retomadas, paginação e feedback pessoal permanecem disponíveis. Aprovar, indicar
que uma referência não corresponde e desfazer continuam sendo avaliações pessoais,
sem modificar a fonte. Correspondência não verificada com a BLIVRE permanece explícita.

## Aplicação do design e organização do código

O design foi aplicado às superfícies, cores semânticas, linhas finas, tipografia,
controles de 4 px e temas escuro/claro. O padrão é carvão quente `#1c1c1c`; o tema
claro usa papel `#f4f4f2`, com azul `#1348dc` nas ações. Os nomes de fonte do guia
usam alternativas locais disponíveis, sem download ou CDN. Elementos promocionais
do documento não foram inseridos no fluxo de estudo.

O domínio de [workspace](../../src/features/workspace/domain/workspace.ts) contém
as operações de abas/divisões e validação. A UI calcula retângulos a partir da
árvore e mantém os conteúdos como irmãos com identidade estável. Assim o movimento
não remonta o player. A persistência passa por uma porta e adaptador local;
não foi acrescentada biblioteca de docking nem alterado o formato do pacote.
O adaptador SQLite expõe disponibilidade e tamanho das mídias para preparar apenas
arquivos existentes. O transporte mantém streaming com intervalos, até oito sessões.

A confirmação manual da sincronização foi registrada em
[consulta de materiais](consulta-materiais-t09.md). Os arquivos originais e seus
estados históricos de proveniência não foram reescritos como aprovação automática.

## Verificação no Fedora 44

As automações exercitam o executável Tauri com bases temporárias e namespace
Bubblewrap sem rede externa, somente loopback para WebDriver e streaming. O piloto
é a revisão local `t09-revision-02`, com um material, 1.935 cues, oito contextos,
54.858.285 bytes de MP3 e 132.987.651 bytes de vídeo. Os arquivos privados continuam
ignorados pelo Git, com permissão de distribuição não verificada.

| Verificação | Resultado |
| --- | --- |
| `npm run check` / `npm run build` | Tipagem, lint sem avisos e frontend aprovados com Node 24.22.1. |
| Domínio TypeScript | `node --test tests/workspace.test.mjs tests/material-address.test.mjs tests/resolve-passage.test.mjs` aprovado. A área de estudo inclui sequência de rearranjos, geometria, colapso de painéis e rejeição de preferências inconsistentes. |
| Integridade Python | 20 testes de categorização/revisão, três de correlação e cinco de preparação bíblica aprovados. |
| Rust | Formatação, `cargo check --locked --offline`, Clippy com `--all-targets -- -D warnings` e 12 testes nativos aprovados. Incluem rollback, reprocessamento, referências repetidas, feedback, instalação concorrente e HTTP com intervalos. |
| Build Tauri | Executáveis debug largo e de 380 px compilados offline, sem instalador. O executável padrão foi recompilado com a janela normal. Permanece o aviso do identificador provisório `.app` para macOS. |
| UX em 380 px | Aprovada sem rede externa: navegação entre painéis, áudio real avançando, mídia fixa, ida/retorno à Bíblia e reprodução em segundo plano. Com fonte a 200%, área e documento continuam com 380 px; player com 108 px, aba de informações com 45 px e área de leitura das informações com 48 px, ambas ajustáveis pela divisória. Legenda permanece dentro da mídia. |
| UX desktop | `tests/workspace-fedora.mjs` aprovado no executável final: pesquisa/filtros/hubs, contexto dedicado, áudio/vídeo reais e seek, retorno à passagem, transcrição paginada, relato, avaliação/desfazer e persistência. Adição, divisão, transferência por menu e eventos de arraste, redimensionamento por mouse/teclado, comparação, fechamento, Bíblias independentes, temas e disposição preservada ao reabrir. O elemento de mídia mantém sua identidade durante a organização. |
| Regressão do leitor | `tests/reader-fedora.mjs` aprovado: cânones/cobertura, busca e paginação, foco, fonte, créditos, retomada e falha de banco induzida. Em 380 px com texto a 200%, leitura de 44 px e 384 px de altura visível, sem transbordamento horizontal. Contrastes medidos: 7,03; 6,76; 15,48. |
| Documentação | Links locais e `git diff --check` conferidos. |

A automação estreita encontrou e motivou correções no dimensionamento: a área
principal tem coluna com mínimo zero, os cabeçalhos ficam compactos, os controles
repetidos vão para o menu e a Bíblia reserva espaço de leitura com rolagem.
A restauração de uma Bíblia duplicada envia somente os campos do contrato nativo;
o rótulo de versículo é usado separadamente para destacar a passagem. A aba ativa
é revelada ao abrir ou alterar o tamanho dos cabeçalhos. A regressão também
reproduziu a área de interação da barra de rolagem sobre o botão A+ no WebKitGTK;
foi reservado espaço à direita da leitura para manter o controle acessível.
O teste verifica que o centro do controle recebe o clique antes de executar
a ação real de mouse, sem disparar eventos React por script.

A abertura simultânea de painéis expôs uma disputa na instalação idempotente do
piloto. Um teste com duas conexões e bloqueio controlado reproduziu a falha
`UNIQUE constraint failed: material_revision.id`. A consulta da revisão existente
e a inserção agora participam da mesma transação `IMMEDIATE`; ambas as chamadas
concluem sem duplicar a revisão. O teste reproduziu o defeito antes da correção
e passou depois da correção.

As três automações foram repetidas em sequência após a última correção nativa e
passaram. O único erro de banco no log final é `no such table: verse_search`,
provocado deliberadamente na base temporária para conferir a apresentação de falhas.
Não houve repetição do erro de revisão duplicada. O arraste das abas é exercitado
com `DragEvent`/`DataTransfer` na WebView; divisórias e controles da leitura recebem
ações reais de ponteiro. As capturas foram inspecionadas em 1100 e 380 px, inclusive
com texto ampliado; ficam em `/tmp/tbs-ux-evidence`, fora do pacote distribuível.

Medições pontuais da regressão sem materiais instalados: abertura com instalação
3.739 ms, capítulo 188 ms, busca 471 ms e reabertura 1.510 ms; SQLite de
23.900.160 bytes. São observações deste teste desktop, sem equivalência com
medições do player ou do Galaxy A20.

Limites: não houve validação Windows, APK ou Galaxy A20. A janela estreita é o
aplicativo desktop nativo com configuração de 380 px; não substitui teste Android.
O piloto contém uma faixa textual e um material real. Reprocessamento e vários
professores são cobertos por fixtures sintéticas do núcleo. Não foram baixados
novos conteúdos nem executada IA durante a consulta. Não houve commit/push.

## Abrir a entrega

O executável debug já compilado pode ser aberto assim:

```bash
cd '/home/matheus/Documents/Projects/The Bible System'
env -u TBS_MATERIAL_PILOT ./src-tauri/target/debug/the-bible-system
```

Na aba Materiais, busque um conteúdo e use **Abrir contexto** ou **Comparar ao lado**.
Também é possível partir de **Bíblia → Josué 1 → Materiais relacionados**. Arraste
abas e divisórias, amplie um painel, alterne Áudio/Vídeo e consulte as informações
sem perder a mídia de vista. Os comandos de recompilação e das automações estão
no [registro da T09](consulta-materiais-t09.md#verificações-e-estado).
