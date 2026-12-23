# Leitor offline no Fedora 44 — E02/T03

> Registro da entrega e das verificações à época. Consulte o [plano atual](../../planejamento/plano.md) para o estado das tarefas.

> Registro histórico da entrega T02/T03. Desde a revisão de 11/11/2026, o app usa
> somente BLIVRE; o pacote BPM está arquivado e não é distribuído. Consulte o
> [acervo atual](../../historico/acervo-inicial.md) e o [plano vigente](../../planejamento/plano.md).

A primeira abertura instala BLIVRE e BPM no SQLite local. O usuário escolhe o
cânon e a passagem. O leitor recupera o último capítulo carregado com sucesso e
o tamanho do texto. A BPM exibe aviso de rascunho em revisão. Créditos, licença
declarada e identificação da fonte ficam disponíveis na leitura.

## Dados e integração

- O build incorpora os dois diretórios preparados na T02, com os hashes dos manifestos
  fixados no código. A instalação valida inventário, hashes, UTF-8, tipos, cobertura,
  ordem, rótulos, notas e chaves estrangeiras. A leitura do JSONL é incremental.
  A transação inclui o índice FTS5 e preserva a biblioteca anterior em caso de falha.
  [Instalador](../../../src-tauri/src/package.rs) · [Contrato](../../historico/pacote-biblico-inicial.md)
- O SQLite 3.54.1 é compilado com o aplicativo. A migração inicial usa
  `PRAGMA user_version`. O banco `library.sqlite3` fica no diretório local de
  dados da aplicação. As preferências ocupam uma tabela própria e guardam
  snapshot, cânon, livro, capítulo e tamanho da fonte.
  [Migração](../../../src-tauri/migrations/0001_reader.sql)
- O leitor consulta um capítulo ou uma página de busca por vez. A busca usa termos
  inteiros do tokenizer `unicode61` do FTS5, com caixa e diacríticos normalizados.
  Os termos devem ocorrer no mesmo versículo, em qualquer ordem. Títulos e notas
  ficam fora do índice. Cada página traz até 20 resultados em ordem de leitura.
  [Consultas](../../../src-tauri/src/reader.rs)
- Os perfis preservam os códigos de origem. Na BPM, a troca de cânon em Ester ou Daniel
  pede nova seleção quando o texto de origem muda. BLIVRE e BPM têm versificações
  próprias e nenhum mapeamento publicado. Na troca de edição, o leitor mantém a
  passagem de origem visível enquanto o usuário escolhe a passagem na nova edição.
  [Resolução de passagens](../../../src/features/bible/application/resolvePassage.ts)
- O painel de materiais mostra a passagem atual e o estado vazio da biblioteca
  local. Backup, NVA, ingestão geral, APK e distribuição ficam nas
  [etapas próprias](../../planejamento/plano.md).

## Reprodução no Fedora

A execução usou Fedora 44 KDE x86_64, Node 24.22.1, Tauri CLI 2.12.4,
WebKitGTK e WebKitWebDriver 2.54.2, tauri-driver 2.1.0 e WebdriverIO 10.2.0.
O Node 24.22.1 atende ao mínimo da versão de WebdriverIO adotada. O WebKitWebDriver
foi extraído localmente do RPM `webkitgtk6.0-2.54.2-1.fc44.x86_64` do Fedora. O
caminho pode ser informado em `TBS_WEBKIT_DRIVER` quando o driver está fora do PATH.
A suíte usa também `bwrap`, `ip` e o comando `sqlite3`.
[Automação WebdriverIO no Tauri](https://v2.tauri.app/develop/tests/webdriver/example/webdriverio/)

```sh
npm ci
npm run check
npm run build
node --test --test-reporter=spec tests/resolve-passage.test.mjs
python3 -B -m unittest discover -s tests/preparation
cargo fmt --manifest-path src-tauri/Cargo.toml -- --check
cargo check --manifest-path src-tauri/Cargo.toml --locked -j 2
cargo clippy --manifest-path src-tauri/Cargo.toml --locked --all-targets -j 2 -- -D warnings
cargo test --manifest-path src-tauri/Cargo.toml --locked --features tauri/custom-protocol -j 2
npm run desktop:build -- --debug --no-bundle -- --locked -j 2
bwrap --unshare-net --bind / / --dev-bind /dev /dev --setenv TBS_OFFLINE 1 \
  node tests/reader-fedora.mjs
```

O WebdriverIO abriu o executável Tauri de depuração com frontend empacotado.
O Bubblewrap isolou o driver, o aplicativo e seus subprocessos em um namespace
com apenas a interface de loopback e sem rota externa. A automação usou esse
loopback e um diretório temporário próprio para os dados do aplicativo.
[Suíte Fedora](../../../tests/reader-fedora.mjs)

## Cenários verificados

| Cenário | Evidência |
| --- | --- |
| Instalação e migração | Quatro testes Rust, com os dois pacotes reais e uma fixture sintética. Cobrem migração repetida e versão incompatível, integridade de FKs, cobertura, UTF-8 inválido, hash incorreto, conflito de versão, reimportação idempotente e rollback de acervo e FTS antes do commit. |
| Referências | Três testes de aplicação cobrem mesma versificação com cobertura, ausência, desconhecido, ambiguidade, falha operacional e correspondências sintéticas 1:N e N:1 com evidências. A automação confirma a troca BLIVRE/BPM sem equivalência implícita e distingue o Ester grego. |
| Leitura e busca | WebdriverIO abriu capítulos dos dois snapshots, alternou perfis, encontrou um livro ausente na BLIVRE, abriu Tobit na BPM, navegou com os controles e conferiu o aviso de rascunho. A busca confirmou caixa, acentos, termos, pontuação, paginação, retorno aos resultados e foco no versículo. Também verificou entrada vazia, zero resultados e falha operacional distinta. O teste SQLite verifica filtro por perfil e exclusão de notas. |
| Retomada e materiais | WebdriverIO fechou e reabriu o executável no mesmo namespace, retomou capítulo e fonte, navegou, buscou e abriu créditos. Verificou avisos para preferências inválidas e passagem indisponível. Abriu e fechou os materiais mantendo a leitura. |
| Acessibilidade | WebdriverIO verificou acesso por teclado, foco no salto para o conteúdo, nos controles e no versículo ou capítulo alvo, nomes dos controles, alvos principais de pelo menos 44 × 44 CSS px, contrastes amostrados e refluxo. |
| Preparação e build | Cinco testes Python da conversão, check/build npm, fmt/check/Clippy Rust e build Tauri aprovados. A CLI mantém o aviso do identificador provisório terminado em `.app`, relativo a bundles macOS. |

## Medição no Fedora

O computador tem Intel Core i7-1255U, 12 CPUs lógicas e 15.663 MiB de RAM.
O corpus contém 69.160 unidades de versículo, das quais 69.131 com texto indexado,
2.591 capítulos e 3.771 notas. Os dois JSONL têm 19.870.137 bytes. A amostra mede
o tempo entre a ação WebDriver e a confirmação do estado na interface, incluindo
o intervalo de observação do teste. A abertura inicial também inclui a criação
da sessão gráfica e a instalação do acervo. O RSS foi lido em `/proc` após leitura
e busca. Páginas compartilhadas podem aparecer em mais de um processo.

| Medida | Amostra do executável de depuração |
| --- | --- |
| Abertura com instalação | 3.531 ms |
| Reabertura com dados e preferências | 602 ms |
| Abertura de Gênesis 1 após seleção | 130 ms |
| Busca `CÉUS, DEUS!` até o primeiro resultado | 216 ms |
| Banco após instalação | 53.493.760 bytes |
| RSS do aplicativo, processo de rede e renderizador | 173.024 + 57.716 + 234.560 KiB, cerca de 454 MiB somados |

Os contrastes medidos foram 5,99:1 no botão principal, 5,89:1 no texto secundário e
15:1 na navegação grafite. Em janela de 380 CSS px, os seletores ficaram em duas
colunas e a largura rolável permaneceu em 380 px. Com a fonte raiz ampliada a 200%
pelo teste, o texto de leitura passou de 22 para 44 CSS px e a largura rolável
continuou em 380 px.
