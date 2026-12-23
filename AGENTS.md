# The Bible System — instruções para agentes

O app baixa palestras do YouTube, reproduz gravações locais com legendas, exporta cortes verticais e oferece leitura offline da BLIVRE. Trabalhe em português brasileiro, por incrementos autorizados.

## Como iniciar uma tarefa

- Identifique a entrega e os critérios de aceite no pedido do usuário e na tarefa do [plano](docs/planejamento/plano.md). Uma tarefa listada depende de autorização para começar. Resolva escolhas críticas com o usuário antes do trabalho dependente.
- Antes de implementar uma nova funcionalidade de grande porte ou uma mudança ampla em um fluxo, crie ou atualize seu PRD (documento de requisitos do produto) em `docs/planejamento/prds/`. Descreva objetivo, escopo, requisitos e critérios de aceite. Vincule o PRD à tarefa correspondente no plano quando ela for aberta. Correções pontuais, refatorações pequenas e ajustes básicos dispensam PRD.
- Abra o guia do fluxo afetado: [baixar mídia](docs/guias/baixar-midia.md), [player e cortes](docs/guias/player-e-cortes.md) ou [Bíblia](docs/guias/biblia-blivre.md).
- Para limites de produto, consulte o [escopo](docs/escopo.md). Para fronteiras técnicas, a [arquitetura](docs/engenharia/arquitetura.md). Para mudanças visuais, siga [DESIGN.md](DESIGN.md) e os tokens existentes.
- Consulte o [registro de decisões](docs/decisoes.md) e o histórico quando precisar investigar a origem de uma escolha. Os pilotos arquivados descrevem versões anteriores.

## Mapa do repositório

| Caminho | Responsabilidade |
| --- | --- |
| `src/app/` | Entrada e composição dos adaptadores e telas |
| `src/features/` | Bíblia, download, player/cortes e área de trabalho |
| `src/infrastructure/` | Adaptadores de mídia, extração, SQLite e preferências |
| `src/shared/` | Componentes reutilizados e tokens visuais |
| `src-tauri/src/`, `src-tauri/migrations/` | Integração nativa, arquivos e banco versionado |
| `tools/material-extraction/` | Núcleo Python do downloader e da exportação |
| `content/` | Fontes, pacotes bíblicos e créditos |
| `tests/` | Testes de comportamento, fixtures e automação do aplicativo |

## Padrões de implementação

- Preserve alterações locais e limite a mudança ao incremento acordado. Para defeitos, reproduza o comportamento antes da correção.
- Use nomes de código em inglês, textos de produto em pt-BR, TypeScript estrito e estado React próximo de quem o usa.
- Mantenha domínio independente de UI e plataforma. A UI recebe contratos de aplicação. SQL, IPC e acesso a arquivos ficam nos adaptadores ou no núcleo nativo.
- Valide dados externos e caminhos na fronteira. Use consultas parametrizadas, transações e migrações ordenadas. Preserve preferências e dados das instalações anteriores.
- Preserve fonte, créditos, idioma e tempos das legendas. Use recursos locais na leitura e reprodução. Trabalho pesado deve ser sob demanda e cancelável.

## Testes obrigatórios

1. Ao concluir **qualquer alteração de código**, execute `npm run check` (tipagem e lint), `npm run build` e os testes automatizados de comportamento pertinentes à mudança. Use fixtures sintéticas ou de origem e condições de uso conhecidas.
2. Para mudanças que afetam um fluxo do usuário no Fedora, execute a suíte funcional correspondente em `tests/*-fedora.mjs` contra o **executável Tauri compilado com a mudança**. O WebdriverIO controla o WebView **WebKitGTK** via `tauri-driver` e `WebKitWebDriver`. Para fluxos offline, isole a rede externa. Em mudanças nativas, execute também as verificações Rust/Tauri aplicáveis.
3. Na etapa Android, instale e exercite o APK com Appium e UiAutomator2. Registre aparelho, plataforma, conteúdo testado e limites. A validação final no A20 exige o aparelho real.
4. Corrija falhas e repita as verificações afetadas. Informe qualquer teste omitido, motivo e impacto. Identifique separadamente resultados de navegador, compilação, demonstrador e aplicativo completo.
5. Mudanças exclusivamente documentais exigem revisão de coerência, caminhos, links e âncoras. Os comandos das suítes por fluxo estão no [guia de ambiente](docs/engenharia/ambiente.md).

## Atualização e encerramento

1. Ao aprovar uma mudança de direção com o usuário, registre data, decisão, motivo e impacto em [decisoes.md](docs/decisoes.md) antes de executar o trabalho dependente.
2. Sempre que o escopo aprovado mudar, atualize `docs/escopo.md` no mesmo incremento. Diferencie o que já está disponível do que ainda depende de implementação. Ajuste as tarefas e os critérios de aceite afetados no [plano](docs/planejamento/plano.md), preservando os IDs.
3. Ao alterar um fluxo, a arquitetura ou um diretório principal, atualize o guia correspondente, a referência técnica ou o mapa acima.
4. Ao encerrar cada tarefa, registre as evidências e limitações da entrega e atualize o checklist único do plano. Marque a tarefa `[x]` quando todos os critérios de aceite e verificações aplicáveis estiverem cumpridos. Se estiver parcial ou bloqueada, mantenha `[ ]` e indique a pendência. Marque o épico `[x]` somente após concluir todas as suas tarefas.

- Ao entregar implementação, informe o resultado, as verificações, as pendências e o comando exato para testar manualmente, com diretório, preparação necessária e local do recurso no app.
- Ao concluir a tarefa, pare e peça autorização específica para commit e push. Quando já concedida para aquela tarefa, faça e verifique ambos antes de iniciar outra.
