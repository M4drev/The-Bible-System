# Acervo bíblico inicial

Seleção de 10/11/2026, delegada pelo usuário. Na T02, o usuário autorizou salvar os
snapshots das três edições e decidiu **começar com BLIVRE e BPM**, após a inspeção da NVA.
As três fontes foram preservadas. BLIVRE/BPM têm pacotes preparados; NVA fica fora do
primeiro leitor. Instalação no aplicativo e testes no Fedora pertencem à T03.

| Edição selecionada | Papel inicial | Cobertura e fonte |
| --- | --- | --- |
| **Bíblia Livre — BLIVRE**, edição Textus Receptus identificada como 2018 no eBible (`porbr2018`) | Leitura inicial em português brasileiro; manter data/versão exatas | 66 livros no [índice do acervo](https://ebible.org/porbr2018/). |
| **Nova Versão de Acesso Livre — NVA** | Edição selecionada, adiada por falhas verificadas na fonte | 66 livros no [site do projeto](https://biblianva.com.br/apenastextoptbr/gen/1/). |
| **Bíblia Portuguesa Mundial — BPM** (`porbrbsl`) | Segunda edição do primeiro leitor; fonte com deuterocanônicos | [Acervo ampliado](https://ebible.org/porbrbsl/) com livros dos dois cânones e outros textos. **É um rascunho em revisão**, conforme o próprio distribuidor. |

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

## Snapshots e conferência T02

| Edição | Evidência local | Resultado |
| --- | --- | --- |
| BLIVRE | [USFX original](../content/sources/porbr2018_usfx.zip), 1.542.519 bytes, SHA-256 `cf13631e6f9f1378d2298d300862d38dfa5bce02deef1eeb1c5006c1c5084597`; [manifesto do pacote](../content/packages/blivre/manifest.json) | 66 livros, 1.189 capítulos, 31.102 unidades de verso, 1.456 notas. Aviso da fonte preservado. Edição Textus Receptus de 2018, sem tratar o ano como identidade dos bytes. |
| BPM | [USFX original](../content/sources/porbrbsl_usfx.zip), 2.017.914 bytes, SHA-256 `0e9e168ae34e8a38b98c21186706de04f76013597a5a311b461abc2afe3d2df2`; [manifesto do pacote](../content/packages/bpm/manifest.json) | 81 entradas, 1.402 capítulos, 38.058 unidades de verso, 2.315 notas. 29 unidades têm nota, sem corpo na fonte. Rascunho em revisão e domínio público conforme o arquivo. |
| NVA | [Lista de 66 revisões, arquivos e hashes](../content/sources/nva-snapshots.json), 5.345.031 bytes em ZIP | 66 livros, 1.189 pastas de capítulos, 31.104 marcadores `\v` separados por espaço, contagem bruta com anomalias. Links CC BY-SA 4.0 nos 66 avisos; créditos de tradutores em cada `manifest.json` original. **Não empacotada**. |

Os ZIP USFX vieram da exportação eBible. Ambos incluem `copr.htm` e metadados; os avisos
originais foram mantidos nos pacotes, que também trazem créditos legíveis offline.
Os hashes confirmam os bytes registrados, sem afirmar verificação das assinaturas
PGP fornecidas no ZIP. A NVA veio do [perfil Door43 indicado pelo site](https://git.door43.org/alexandre_brazil), com um commit fixo por livro.

**NVA adiada por decisão do usuário.** A inspeção de `2SA/17/05.txt` mostrou um título
isolado em vez do trecho; a [página oficial de 2 Samuel 17](https://biblianva.com.br/apenastextoptbr/2sa/17/)
confirma o salto de 4 para 8. Há rótulo `7` repetido no snapshot de 1 Samuel 7,
marcadores vazios/repetidos em 1 Crônicas 17, 2 Crônicas 6, Jó 25/40 e Salmos 136,
e cinco formas `\v` sem espaço entre marcador e número. O site oficial não é uma
correção automática da fonte. Não preencher lacunas com outra tradução, corrigir
por IA nem transformar contagem bruta em cobertura validada. Revisar antes de liberar.

## Perfil católico e identidade da BPM

O perfil segue os 73 livros do [Catecismo, § 120](https://www.vatican.va/archive/cathechism_po/index_new/p1s1c2_50-141_po.html).
A contagem verificada é 73 entradas disponíveis na BPM e 66 na BLIVRE; selecionar o
perfil católico na BLIVRE não acrescenta texto. Catálogo da BPM continua com 81 entradas.

- Os sete livros adicionais estão disponíveis com códigos `TOB`, `JDT`, `WIS`, `SIR`,
  `BAR`, `1MA` e `2MA`. `BAR` inclui Carta de Jeremias em 6.
- No perfil católico da BPM, Ester aponta à fonte `ESG` (10 capítulos) e Daniel a
  `DAG` (14 capítulos). `EST` e `DAN` continuam no catálogo e no perfil protestante.
  `ESG` é uma variante integral da Septuaginta; a introdução da edição identifica
  acréscimos integrados ao texto. Preservar labels e saltos, como `ESG.4.5` → `ESG.4.7`.
- `DAG` contém o cântico em 3, Susana em 13 e Bel e o Dragão em 14. Esses códigos
  não afirmam igualdade de número com outra edição. Os seis outros livros/entradas
  da BPM fora desses perfis ficam preservados no snapshot e catálogo.
- Unidades com nota e sem corpo, como `SIR.1.5` e `ACT.8.37`, ficam `text: null`,
  com nota distinta, sem criar texto bíblico nem indexar a nota como verso.

Os [perfis por edição](../content/packages/bpm/canon-profiles.json) são mapeamentos de
livros, não uma tabela de equivalência entre passagens. Versificações permanecem em
namespaces separados; nenhuma equivalência entre edições foi publicada neste pacote.
T03 precisa tratar esse estado explícito e testar mapeamento conhecido com fixtures.

## Verificações da preparação

`python3 -B -m unittest discover -s tests/preparation`: cinco cenários aprovados
(labels compostos, notas, Unicode/poesia, vazio inválido e duplicação).
`python3 -B tools/prepare_initial_bibles.py`: gera os dois pacotes sem rede.
Conferidos bytes/hashes dos arquivos, totais, vínculos de notas, unicidade de livros,
capítulos e labels, presença de nota nas 29 unidades sem corpo e cobertura dos perfis.
A auditoria dos originais NVA conferiu os 66 hashes e as URLs de licença CC BY-SA 4.0;
a inspeção revelou os defeitos documentados. A revisão é estrutural e por amostragem,
sem afirmar auditoria editorial integral ou equivalência entre edições.

`npm run check` e `npm run build` aprovados após a ferramenta de preparação.
Links locais e `git diff --check` revisados. Nessa entrega não houve alteração nativa
nem leitura em SQLite/Tauri; testes de execução, acessibilidade e desempenho são T03.
