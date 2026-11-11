# Plano de implementação

Checklist único do projeto, para o usuário e a IA. Estado inicial: 10/11/2026.
A ordem é proposta; incluir uma tarefa não autoriza sua execução nem aprova decisões
pendentes. Seguir os limites do [AGENTS.md](../AGENTS.md).

Cada tarefa reúne uma entrega; os bullets abaixo dela são seus requisitos obrigatórios.
Marcar `[x]` somente após cumprir todos os requisitos e verificações aplicáveis, com
evidência na documentação da entrega. Trabalho parcial fica `[ ]` com nota curta.
Marcar o épico quando todas as suas tarefas terminarem. Os IDs foram reorganizados
neste agrupamento; preservá-los nas próximas atualizações. T02 e T03 concluídas em 10/11/2026.

- [x] **E01 — Fundamentos e ambiente**

  - [x] **T01** Consolidar os fundamentos e preparar o ambiente
    - Registrar visão, MVP, cânones, plataformas e ordem de testes nos [requisitos](requisitos.md).
    - Consolidar Tauri 2, React, TypeScript, Vite e SQLite na [arquitetura](pesquisa-arquitetura.md).
    - Documentar [relações e importação](relacoes-e-importacao.md) e [identidade das passagens](referencias-e-versificacao.md).
    - Selecionar BLIVRE, NVA e BPM e registrar fontes e condições de uso no [acervo](acervo-inicial.md).
    - Criar o esqueleto e registrar referências e direção visual inicial em [DESIGN.md](../DESIGN.md).
    - Instalar dependências, gerar lockfiles e verificar build e abertura do Tauri no Fedora; [evidências](preparacao-ambiente.md).

- [ ] **E02 — Biblioteca e leitura offline**

  - [x] **T02** Preparar a primeira entrega do leitor
    - Concluída no recorte aprovado: pesquisa, visual e escopo registrados; snapshots conferidos, BLIVRE/BPM preparados e NVA adiada. Evidências: [pesquisa](pesquisa-projetos-abertos.md), [escopo](primeiro-leitor.md) e [pacote proposto](pacote-biblico-inicial.md).
    - Pesquisar projetos abertos, formatos, dados e licenças; registrar o que aproveitar na [arquitetura](pesquisa-arquitetura.md).
    - Validar com o usuário a composição do leitor e os tons propostos em [DESIGN.md](../DESIGN.md).
    - Fechar escopo e critérios do primeiro leitor; decidir o recorte de busca, fonte, retomada e backup.
    - Especificar o pacote inicial versionado, metadados, integridade e fixtures, conforme [referências](referencias-e-versificacao.md) e [contrato](relacoes-e-importacao.md).
    - Preparar snapshots, créditos e cobertura das três edições; empacotar BLIVRE/BPM, registrar o adiamento da NVA e conferir perfis e ressalvas da BPM no [acervo](acervo-inicial.md).

  - [x] **T03** Implementar e validar o leitor offline no Fedora 44
    - BLIVRE e BPM instaladas em SQLite. Leitura, busca, retomada e acessibilidade verificadas no executável Tauri com rede externa isolada. [Evidências e medições](leitor-offline-fedora.md).
    - Implementar SQLite nativo, migrações e adaptadores apenas para os dados desta entrega.
    - Instalar os pacotes iniciais localmente com validação e transação, sem importador geral de arquivos.
    - Implementar leitura por capítulo e seleção de edição, cânon, livro e capítulo, seguindo [DESIGN.md](../DESIGN.md).
    - Incluir busca textual offline, ajuste de fonte e retomada automática conforme o [escopo aprovado](primeiro-leitor.md); backup posterior.
    - Tratar troca de edição, correspondência desconhecida, conteúdo ausente e falha, conforme [versificação](referencias-e-versificacao.md).
    - Oferecer “Materiais relacionados” pela passagem, com vínculos locais preparados ou estado vazio, conforme [contrato](relacoes-e-importacao.md).
    - Testar integridade, migrações, referências e leitura após reabrir sem rede; automatizar o Tauri com WebdriverIO e registrar acessibilidade e desempenho.

  - [ ] **T04** Entregar dicionários e expansão da biblioteca
    - Selecionar fontes, cobertura e licenças de dicionários gregos, hebraicos e aramaicos no [acervo](acervo-inicial.md).
    - Confirmar o recorte de lemas, definições, transliteração, morfologia e alinhamento lexical dos [requisitos](requisitos.md).
    - Implementar consulta offline dos recursos aprovados, com fonte, diacríticos e suporte à escrita RTL.
    - Adicionar Bíblias e léxicos por pacotes documentados sem alterar código; testar pacote inválido, reimportação e ausência de alinhamento.

- [ ] **E03 — MVP multiplataforma e distribuição**

  - [ ] **T05** Entregar e validar o APK no Galaxy A20
    - Após os primeiros testes no PC, preparar SDK/NDK, gerar APK e registrar Android/WebView do A20.
    - Adaptar navegação, leitura, arquivos e ciclo de vida ao celular.
    - Automatizar instalação e fluxos offline do APK com Appium + UiAutomator2 no A20 real.
    - Medir memória, responsividade, armazenamento e bateria com acervo identificado; corrigir os problemas encontrados.

  - [ ] **T06** Preparar e validar a distribuição Linux e Windows
    - Definir licença do código, identidade, ícones, créditos e condições de distribuição do conteúdo.
    - Ativar bundles e validar instalação, abertura e atualização no Fedora.
    - Compilar e testar o aplicativo e o instalador no Windows, incluindo leitura offline.
    - Conferir as entregas Linux, Windows e APK e documentar instalação, preparação do acervo e limitações.

- [ ] **E04 — Estudo focado e materiais relacionados**

  - [ ] **T07** Entregar a leitura palavra a palavra
    - Após a base e os dicionários, confirmar modo manual/automático, controles e consulta de significados.
    - Implementar tela cheia com avanço por palavra inteira e recursos lexicais disponíveis.
    - Validar comportamento, acessibilidade e consumo no Fedora e depois no A20.

  - [ ] **T08** Preparar a ingestão e o piloto de materiais
    - Escolher autores, links, direitos e formatos de aproximadamente cinco podcasts e alguns vídeos, com uma ou duas pessoas por material.
    - Criar a skill de pesquisa e inclusão de materiais, seguindo o [contrato](relacoes-e-importacao.md).
    - Implementar registros de materiais, versões, arquivos, trechos, professores e temas, com IDs e proveniência; sem identificar falantes.
    - Preparar ingestão fora do leitor: de vídeos online obter áudio e legendas, preservando idioma, fonte e posição.
    - Gerar e revisar citações explícitas e indiretas; preservar repetições, ambiguidades e revisões manuais antes de disponibilizar o piloto offline.

  - [ ] **T09** Entregar player, hubs e navegação entre conteúdos
    - Abrir materiais na posição citada a partir da Bíblia e retornar à passagem, usando os mesmos vínculos.
    - Implementar player com citações atuais/próximas e seleção separada de legendas publicadas e automáticas.
    - Implementar hubs de professores e temas com busca, filtros, escopo explícito e contagem de materiais distintos disponíveis localmente.
    - Permitir comparação de versões e materiais, sem classificar interpretações ou divergências teológicas.
    - Validar o piloto conforme o [contrato](relacoes-e-importacao.md), incluindo navegação, repetições e avanço/retorno no player; só então ampliar para dezenas de materiais.

- [ ] **E05 — Intercâmbio de conteúdo**

  - [ ] **T10** Entregar importação e exportação de arquivos e pacotes
    - Detalhar formatos aceitos, compatibilidade e limites de importação/exportação conforme o [contrato](relacoes-e-importacao.md).
    - Implementar detecção, validação, referências e transação, preservando IDs, autoria e revisões sem duplicar registros.
    - Permitir importação local de materiais de outros usuários, inclusive vídeos, com formatos/codecs definidos e tratamento seguro dos arquivos.
    - Testar reimportação, conflitos, corrupção, interrupção e entradas maliciosas; manter o acervo anterior íntegro em falhas.

- [ ] **E06 — Evoluções posteriores**

  - [ ] **T11** Definir próximas entregas e ampliar os recursos de estudo
    - Confirmar prioridade e recorte das próximas entregas dos [requisitos](requisitos.md), incluindo dados pessoais e backup ainda não acordados.
    - Implementar impressão de passagens e estudos com fontes e créditos.
    - Implementar conteúdo contextual e testemunhos com fontes, proveniência de sugestões de IA e regras de inclusão definidas.
    - Implementar grafo sobre os vínculos existentes, sem inferir relações transitivas como fatos.

  - [ ] **T12** Avaliar IA local, mapas offline e identificação de participantes
    - Avaliar IA local com evidências, abstenção e medições no A20 antes de decidir sua implementação.
    - Pesquisar fontes, licenças e pacotes de mapas offline antes de implementar navegação geográfica.
    - Avaliar identificação de participantes e atribuição de falas em etapa própria, preservando os vínculos já existentes.
