# The Bible System

Estudo bíblico offline com Bíblias, dicionários e relações entre passagens,
materiais de estudo e contexto histórico. O projeto está na definição de requisitos.
O modelo prevê hubs por professor e por tema/princípio, além de citações acompanhando
a reprodução, todos consultando os mesmos vínculos locais.

- [Requisitos e decisões pendentes](docs/requisitos.md)
- [Pesquisa inicial de stack e arquitetura](docs/pesquisa-arquitetura.md)
- [Relações explícitas e importação futura](docs/relacoes-e-importacao.md)
- [Três edições selecionadas e cânones](docs/acervo-inicial.md)
- [Instruções para agentes e checklist](AGENTS.md)
- [Base de UX, tokens e componentes](Design.md)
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
leitor, corpus, banco conectado ou importação. A etapa atual continua sendo definição
e preparação; a pesquisa profunda de projetos abertos e a referência visual estão pendentes.

## Comandos preparados para a etapa de implementação

Com Node 24 e dependências instaladas futuramente:

```sh
npm run dev
npm run check
npm run build
```

`check` verifica tipos e lint; não é uma suíte de testes de comportamento. A primeira
instalação deverá gerar e versionar o `package-lock.json`. As versões diretas do
manifesto são iniciais e ainda não passaram pela verificação completa de instalação/build.

Os scripts `npm run desktop:dev` e `npm run desktop:build` exigem Rust, CLI Cargo
do Tauri 2 e [pré-requisitos nativos](https://v2.tauri.app/start/prerequisites/).
`npm run android:init`, `npm run android:dev` e `npm run android:build` exigem também
o ambiente Android. A CLI pode ser preparada na etapa apropriada conforme a
[documentação do Tauri](https://v2.tauri.app/develop/).

O bundle de distribuição está desativado e o ícone/identificador são provisórios.
SQLite tem contratos e local de adaptadores definidos, sem driver/conexão implementados.
Nenhum instalador ou APK foi gerado/validado. Ingestão online e importação geral de
materiais ficam para entregas posteriores. Não instalar dependências nem iniciar
funcionalidades nesta etapa estrutural; ver os limites em `AGENTS.md`.
