# The Bible System

Estudo bíblico offline com Bíblias, dicionários e relações entre passagens,
materiais de estudo e contexto histórico. O primeiro leitor roda com BLIVRE e BPM no Fedora 44.
O modelo prevê hubs por professor e por tema/princípio, além de citações acompanhando
a reprodução, todos consultando os mesmos vínculos locais.

- [Requisitos e decisões pendentes](docs/requisitos.md)
- [Pesquisa inicial de stack e arquitetura](docs/pesquisa-arquitetura.md)
- [Relações explícitas e importação futura](docs/relacoes-e-importacao.md)
- [Três edições selecionadas e cânones](docs/acervo-inicial.md)
- [Instruções para agentes](AGENTS.md)
- [Plano de implementação — épicos e tarefas](docs/plano-implementacao.md)
- [Base de UX, tokens e componentes](DESIGN.md)
- [Identidade das passagens e correspondência entre edições](docs/referencias-e-versificacao.md)

Confirmado em 10/11/2026: instaladores Windows/Linux e APK Android no MVP;
preparação inicial pela internet e uso posterior offline; Galaxy A20 como aparelho
de referência mínimo; suporte aos cânones protestante e católico e aproximadamente
três versões bíblicas iniciais: BLIVRE, NVA e BPM. A BPM é uma edição ampliada em
revisão, com livros deuterocanônicos; ver as observações no documento do acervo.

Stack consolidada: **Tauri 2 + React + TypeScript + Vite + SQLite**.
Primeiro desenvolvimento/testes no Fedora 44; depois APK no Galaxy A20 com automação
mobile; depois outras plataformas. Testar funcionalidades conforme forem implementadas.

O executável Tauri instala os snapshots de BLIVRE e BPM no SQLite local.
O leitor abre capítulos, busca versículos, ajusta a fonte e retoma a última passagem.
A BPM aparece com aviso de rascunho e os créditos das duas edições ficam disponíveis
no aplicativo. Consulte as [evidências do leitor no Fedora](docs/leitor-offline-fedora.md).

## Preparação e comandos

Usar Node 24.22.1 (`.nvmrc`). As dependências npm têm versões diretas fixadas e resolução
registrada em `package-lock.json`. Para reproduzir a instalação:

```sh
npm ci
npm run check
npm run build
```

`check` verifica tipos e lint; não é uma suíte de testes de comportamento. `build`
gera o frontend em `dist/`. `npm run dev` abre o servidor Vite e `npm run preview`
serve o build no navegador. Para acessar o acervo e exercitar o leitor, use o
executável Tauri.

Os scripts `npm run desktop:dev` e `npm run desktop:build` usam a CLI Cargo do Tauri 2.
Precisam do Rust/Cargo e dos [pré-requisitos nativos](https://v2.tauri.app/start/prerequisites/).
Quando o Rust estiver instalado via rustup sem alteração automática do PATH, preparar
o terminal atual antes de usar os scripts nativos:

```sh
. "$HOME/.cargo/env"
```

A versão da CLI e os comandos de instalação, as verificações e suas limitações estão
no [registro de preparação do ambiente](docs/preparacao-ambiente.md). As dependências
da aplicação Rust são registradas em `src-tauri/Cargo.lock`; ao verificá-las novamente:

```sh
cargo fmt --manifest-path src-tauri/Cargo.toml -- --check
cargo check --manifest-path src-tauri/Cargo.toml --locked
cargo clippy --manifest-path src-tauri/Cargo.toml --locked --all-targets -- -D warnings
npm run desktop:build -- --debug --no-bundle -- --locked -j 2
./src-tauri/target/debug/the-bible-system
```

Os comandos da suíte nativa, do WebdriverIO e do isolamento de rede estão no
[registro da T03](docs/leitor-offline-fedora.md).

`npm run android:init`, `npm run android:dev` e `npm run android:build` exigem também
o ambiente Android (SDK/NDK), a preparar na etapa mobile. A ordem continua sendo
Fedora 44 primeiro e Galaxy A20 depois. Compilação não equivale a validação dos fluxos
no aplicativo ou no aparelho.

O bundle de distribuição está desativado e o ícone/identificador são provisórios.
A validação da T03 usa o executável desktop no Fedora. A NVA foi adiada após
conferência. Instaladores, APK, ingestão e importação geral seguem nas etapas
próprias do [plano](docs/plano-implementacao.md).
