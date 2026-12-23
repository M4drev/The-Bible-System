# Plano de implementação

**Prioridade atual:** refinar as funcionalidades existentes no PC. O próximo incremento depende de pedido específico do usuário. Cada tarefa conserva o ID original. Abaixo estão os aceites vigentes e as evidências de entregas anteriores.

## PRDs

- [Busca local em pregações com RAG](prds/busca-local-em-pregacoes-com-rag.md) — requisitos registrados para implementação futura, sujeita a autorização específica.

## Entregas em uso

- **E02 — Biblioteca e leitura offline** (T02 e T03 entregues, T04 cancelada)
  - [x] **T02 — Preparar pacote bíblico.** Preservar original, origem, créditos, cobertura e revisão. O pacote publicado é BLIVRE. [Manifesto](../../content/packages/blivre/manifest.json) e [conferência das fontes](../historico/acervo-inicial.md#snapshots-e-conferência-t02).
  - [x] **T03 — Leitor offline.** Abrir capítulo, buscar texto, ajustar fonte e retomar a passagem. Preservar a indisponibilidade das referências de edições retiradas. [Testes no Fedora](../engenharia/evidencias/leitor-offline-fedora.md) e [migração para BLIVRE](../historico/decisoes-de-escopo.md#verificação-desta-revisão).
- [x] **T14 (E04) — Baixar mídia.** Selecionar itens, formato e destino. Preservar as faixas pt-BR disponíveis, origem e estado do download, inclusive em cancelamentos. [Verificações da integração](../engenharia/evidencias/integracao-extracao-t14.md#verificações).
- [x] **E09 — Reprodução local e cortes**
  - [x] **T15 — Abrir pasta, assistir e exportar.** Marcar e visualizar o intervalo, exportar MP4 vertical com os tempos da legenda e acompanhar a exportação durante a reprodução. [Conferência no Fedora](../engenharia/evidencias/cortes-verticais.md#conferência-no-fedora-44).

## Pausado

- [ ] **E03 — Validação móvel**
  - [ ] **T05 — Aplicativo completo no Galaxy A20.** Adaptação e validação pausadas em 21/12/2026 para refino no PC. [Decisão](../decisoes.md) e [teste do demonstrador no M32](../engenharia/evidencias/teste-player-m32.md).
    - Na retomada autorizada, instalar o APK completo e testar com Appium e UiAutomator2 em aparelho real. Conferir leitura e busca offline, download com VTT, escolha de pasta, reprodução e exportação.
    - Conferir toque, tela cheia horizontal, legenda, rotação e retorno pelo Voltar preservando posição e estado. Medir memória, responsividade, armazenamento e bateria com mídia identificada. Exercitar interrupções, retomada e pouco espaço.
    - Registrar aparelho, versão do Android/WebView e limites. Conferir instalação e execução nos alvos desktop antes de concluir a validação final.

## Fora da fila atual

- **E04/T08 e T09** foram entregas do piloto de categorização e consulta, retiradas do produto. T14 permanece em uso.
- **T04**, **E05/T10** e **E06/T11** saíram do escopo (dicionários, intercâmbio de pacotes de materiais e descoberta por relações).
- **E07/T13** (outras edições bíblicas) e **E08/T07** (leitura palavra a palavra) permanecem como ideias sem prioridade atual.

Os critérios e resultados das etapas anteriores estão no [planejamento histórico](../historico/plano-implementacao.md).

## Manutenção documental

23/12/2026 — Reorganização do contexto dos agentes. Escopo, plano e decisões têm endereços próprios. Os guias ligam cada fluxo aos respectivos testes. A arquitetura reúne as regras aprovadas para operações de mídia. Conferidos os destinos de 306 links locais e 40 âncoras em 45 documentos. O conteúdo de DESIGN.md foi comparado com a versão anterior e permaneceu idêntico.
