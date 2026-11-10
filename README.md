# The Bible System

Estudo bíblico offline com Bíblias, dicionários e relações entre passagens,
materiais de estudo e contexto histórico. O projeto está na definição de requisitos.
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

Há um esqueleto autorizado de pastas, configurações, contratos e uma tela estática de
biblioteca vazia. O desenvolvimento das funcionalidades ainda não começou: não há
leitor, banco conectado ou importação. Há snapshots e pacotes preparados fora do app. A etapa atual continua sendo definição
e preparação. As referências visuais e a direção inicial estão em `DESIGN.md`; a
pesquisa de projetos abertos está registrada em [comparação](docs/pesquisa-projetos-abertos.md). A instalação das dependências
e a verificação do esqueleto foram autorizadas em 10/11/2026.

## Preparação e comandos

Usar Node 24 (`.nvmrc`). As dependências npm têm versões diretas fixadas e resolução
registrada em `package-lock.json`. Para reproduzir a instalação:

```sh
npm ci
npm run check
npm run build
```

`check` verifica tipos e lint; não é uma suíte de testes de comportamento. `build`
gera o frontend em `dist/`. `npm run dev` abre o servidor Vite e `npm run preview`
serve o build para inspeção no navegador.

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
cargo clippy --manifest-path src-tauri/Cargo.toml --locked -- -D warnings
```

`npm run android:init`, `npm run android:dev` e `npm run android:build` exigem também
o ambiente Android (SDK/NDK), a preparar na etapa mobile. A ordem continua sendo
Fedora 44 primeiro e Galaxy A20 depois. Compilação não equivale a validação dos fluxos
no aplicativo ou no aparelho.

O bundle de distribuição está desativado e o ícone/identificador são provisórios.
SQLite tem contratos e local de adaptadores definidos, sem driver/conexão implementados.
Nenhum instalador ou APK foi gerado/validado. O usuário iniciou o E02 pela [preparação do primeiro leitor](docs/primeiro-leitor.md),
aprovou a [proposta visual](docs/design/leitor-proposta.png) e autorizou os snapshots
das três edições. BLIVRE e BPM entram primeiro; a NVA foi adiada após conferência.
Ingestão e importação
geral continuam nas etapas futuras. Ver limites em `AGENTS.md`.
