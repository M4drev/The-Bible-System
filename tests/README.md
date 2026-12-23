# Testes de comportamento

As [regras obrigatórias](../AGENTS.md#testes-obrigatórios) se aplicam a toda mudança de código. Os [comandos por fluxo e pré-requisitos](../docs/engenharia/ambiente.md#verificar-uma-mudança) partem da raiz do projeto.

| Fluxo | Cobertura |
| --- | --- |
| Bíblia | [Resolução de passagens](resolve-passage.test.mjs), [instalação do pacote](../src-tauri/src/package_tests.rs), [leitor SQLite](../src-tauri/src/reader_tests.rs) e [aplicativo no Fedora](reader-fedora.mjs). A [preparação](preparation/) usa fixtures separadas. |
| Download | [Integração Tauri](extraction-fedora.mjs) e [núcleo Python](../tools/material-extraction/tests/). O modo TBS_EXTRACTION_FIXTURE=1 usa fonte controlada para testar seleção, download, VTT, manifesto e cancelamento. |
| Player e cortes | [Campos de tempo](player-time.test.mjs), [processamento de mídia](../tools/material-extraction/tests/test_clips.py) e [automação com mídia sintética no Tauri](clips-fedora.mjs). A [prévia de encerramentos](encerramento-cortes/index.html) abre no navegador para comparação visual. |
| Área de trabalho | [Estado das abas e painéis](workspace.test.mjs). |
| Mobile | [Demonstrador do player](mobile-player/README.md) com Appium e UiAutomator2. O estado da validação do aplicativo completo está no [plano](../docs/planejamento/plano.md). |

As suítes de [categorização](categorization/), [alinhamento](alignment/) e [consulta da T09](materials-fedora.mjs) documentam o piloto antigo. Cenários e resultados estão nos registros históricos de [processamento](../docs/historico/processamento-transcricoes.md) e [consulta](../docs/historico/consulta-materiais-t09.md).
