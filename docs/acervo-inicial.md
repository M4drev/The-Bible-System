# Acervo bíblico inicial

Seleção de 10/11/2026, delegada pelo usuário. Não foram baixados ou integrados textos
nesta etapa. A seleção das edições está feita; os pacotes serão preparados na implementação da base.

| Edição selecionada | Papel inicial | Cobertura e fonte |
| --- | --- | --- |
| **Bíblia Livre — BLIVRE**, edição Textus Receptus identificada como 2018 no eBible (`porbr2018`) | Leitura inicial em português brasileiro; manter data/versão exatas | 66 livros no [índice do acervo](https://ebible.org/porbr2018/). |
| **Nova Versão de Acesso Livre — NVA** | Segunda tradução em português brasileiro para comparação | 66 livros no [site do projeto](https://biblianva.com.br/apenastextoptbr/gen/1/). |
| **Bíblia Portuguesa Mundial — BPM** (`porbrbsl`) | Terceira tradução em português brasileiro; fonte inicial com deuterocanônicos | [Acervo ampliado](https://ebible.org/porbrbsl/) com livros dos dois cânones e outros textos. **É um rascunho em revisão**, conforme o próprio distribuidor. |

## Condições de uso e proveniência

- BLIVRE: o arquivo `porbr2018` declara **CC BY 4.0**, com atribuição aos autores,
  fonte e edição. Preservar o aviso do arquivo efetivamente utilizado, sem presumir
  que outros snapshots do projeto tenham metadados idênticos.
  [Créditos da edição](https://ebible.org/porbr2018/copyright.htm).
- NVA: o site oficial identifica **CC BY-SA 4.0** e aponta sua fonte no Door43.
  Preservar atribuição e licença do texto/dados, registrando adaptações se houver.
  [Fonte e licença publicadas pelo projeto](https://biblianva.com.br/apenastextoptbr/gen/1/).
- BPM: o eBible identifica **domínio público**, dialeto brasileiro e situação de
  tradução em revisão; oferece formatos estruturados USFM/USFX.
  [Metadados e downloads](https://www.ebible.org/Scriptures/details.php?id=porbrbsl).

Escolhi essas fontes por combinarem português brasileiro e condições explícitas
de redistribuição. Não incluí uma edição comercial conhecida apenas porque aparece
em outro aplicativo ou repositório. As três não constituem auditoria de qualidade textual.

## Cânones e ressalva da BPM

O aplicativo terá perfis **protestante (66 livros)** e **católico (73 livros)**.
Perfil de cânon, edição e sistema de versificação são conceitos separados.
BLIVRE e NVA não ganham livros adicionais ao selecionar o perfil católico.
Quando uma edição não contiver um livro, indicar a indisponibilidade e oferecer
seleção de outra edição, sem misturar traduções silenciosamente.

A BPM foi escolhida para cobrir os deuterocanônicos na base inicial. **Isso não a
torna uma edição católica aprovada por uma autoridade eclesiástica.** Seu catálogo é
mais amplo que 73 livros e inclui versões gregas de Ester e Daniel em entradas próprias.
Na preparação, mapear os textos ao perfil de cânon preservando as referências originais;
não contar entradas do arquivo como se fossem automaticamente livros canônicos nem
concatenar variantes integrais como se fossem apenas acréscimos.

Por estar em revisão, a BPM será identificada assim no seletor e nos metadados; não
será a edição padrão inicial. A conferência editorial do pacote deve incluir os
deuterocanônicos, trechos gregos e correspondência de numeração. Essa conferência
acompanha a implementação dos dados, sem condicionar a escolha da stack.

## Preparação dos pacotes na etapa da base

Registrar snapshot/data, URL, licença, idioma, cobertura, IDs dos livros, versificação
e hash do arquivo. Preferir exportações estruturadas da própria fonte a copiar
apresentações HTML. Conferir livros/capítulos e amostras textuais antes de disponibilizar.
Preservar texto e notas separadamente; não modernizar ou corrigir o texto bíblico por IA.

Pacotes e mapeamentos serão testados durante sua implementação, primeiro no Fedora 44.
Dicionários gregos, hebraicos e aramaicos permanecem parte da evolução da base; suas
fontes serão selecionadas na pesquisa específica, sem bloquear o primeiro leitor.
