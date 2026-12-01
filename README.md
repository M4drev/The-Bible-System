# The Bible System

Leitor bíblico BLIVRE e player local para assistir, marcar e compartilhar cortes verticais com a legenda do YouTube. Veja [como abrir uma gravação e salvar um corte](docs/cortes-verticais.md).

- [Requisitos e decisões pendentes](docs/requisitos.md)
- [Pesquisa inicial de stack e arquitetura](docs/pesquisas/pesquisa-arquitetura.md)
- [Relações explícitas e importação futura](docs/relacoes-e-importacao.md)
- [Categorização e consulta dos materiais](docs/categorizacao-materiais.md)
- [Consulta do piloto local — T09](docs/consulta-materiais-t09.md)
- [Acervo atual e cobertura dos cânones](docs/acervo-inicial.md)
- [Revisão de escopo e evidências](docs/decisoes-de-escopo.md)
- [Instruções para agentes](AGENTS.md)
- [Plano de implementação — épicos e tarefas](docs/plano-implementacao.md)
- [Base de UX, tokens e componentes](DESIGN.md)
- [Identidade das passagens e correspondência entre edições](docs/referencias-e-versificacao.md)

Confirmado em 10/11/2026: instaladores Windows/Linux e APK Android no MVP;
preparação inicial pela internet e uso posterior offline; Galaxy A20 como aparelho
de referência mínimo; suporte aos cânones protestante e católico no modelo. A revisão
de 11/11/2026 prioriza novas versões bíblicas consolidadas depois do núcleo de materiais. A edição atual
é BLIVRE; livros ausentes em um perfil não são preenchidos por outra tradução.

Stack consolidada: **Tauri 2 + React + TypeScript + Vite + SQLite**.
Desenvolvimento/testes por incremento no Fedora 44; validação mobile no Galaxy A20
por último, depois das funcionalidades previstas no plano.

O executável Tauri instala BLIVRE no SQLite local. O leitor abre capítulos,
busca versículos, ajusta a fonte e retoma a última passagem. Créditos ficam disponíveis
no aplicativo. A migração retira as edições em rascunho de instalações existentes.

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
Fedora 44 por incremento e Galaxy A20 na última etapa do plano. Compilação não equivale a validação dos fluxos
no aplicativo ou no aparelho.

O bundle de distribuição está desativado e o ícone/identificador são provisórios.
A validação da T03 usa o executável desktop no Fedora. A NVA foi adiada após
conferência. Instaladores, APK, ingestão e importação geral seguem nas etapas
próprias do [plano](docs/plano-implementacao.md).

Para abrir o build atual e testar manualmente no Fedora:

```sh
cd "/home/matheus/Documents/Projects/The Bible System"
./src-tauri/target/debug/the-bible-system
```

A biblioteca deve mostrar somente BLIVRE. Se a retomada apontava à edição retirada,
escolher um cânon e uma passagem disponível; o aplicativo informa a indisponibilidade.

## Assistir e fazer cortes

Em **Baixar mídia**, cole os links do YouTube e escolha a qualidade e o destino.
Para ficar só com o áudio e a legenda, selecione **Não baixar vídeo**.
As faixas originais em português do Brasil disponíveis acompanham o download.
Em **Materiais**, abra a pasta de uma gravação. Marque início e fim enquanto assiste
e clique em **Exportar MP4 com legenda**. O botão **Abrir pasta do corte** leva ao arquivo.

O desktop usa Python, yt-dlp, FFmpeg e FFprobe instalados localmente. Para instalar
as ferramentas de download e consultar os formatos, veja o [guia do núcleo](tools/material-extraction/README.md).
