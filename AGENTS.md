# The Bible System — instruções para agentes

## Objetivo e estado atual

Aplicativo de estudo bíblico que relaciona passagens a materiais, idiomas originais,
contextos históricos e aplicações práticas. A orientação do produto é ajudar a
compreender a graça de Deus e de Jesus, com fontes consultáveis e uso offline.

Estamos na definição de requisitos e na preparação da estrutura. O desenvolvimento
funcional ainda não começou. Não iniciar funcionalidades ou baixar acervos antes de
concluir as decisões e a pesquisa previstas para essa etapa. Em 10/11/2026, o usuário autorizou avançar na
instalação de dependências, geração de lockfiles e verificação do esqueleto existente.
O usuário autorizou especificamente criar pastas, arquivos de configuração, contratos
iniciais e documentos de arquitetura/design. Essas autorizações permitem o esqueleto
atual e sua preparação, mas não liberam a implementação do leitor, banco ou importadores.
O usuário pediu desenvolvimento incremental e participação nas escolhas críticas.

Leia [os requisitos](docs/requisitos.md) e, ao discutir tecnologia,
[a pesquisa de arquitetura](docs/pesquisa-arquitetura.md). Documentos e comunicação
em português brasileiro. Não tratar propostas nesses documentos como decisões aprovadas.
Para relações e importação futura, consultar [o contrato de dados](docs/relacoes-e-importacao.md).
As edições selecionadas e suas fontes estão em [acervo inicial](docs/acervo-inicial.md).
Consultar [DESIGN.md](DESIGN.md) para UX e [referências e versificação](docs/referencias-e-versificacao.md)
para a identidade das passagens. As referências visuais foram recebidas e a direção
inicial está registrada em `DESIGN.md`; tons e composições propostos aguardam avaliação visual.

## Decisões confirmadas

- MVP instalável em Windows e Linux; APK Android também no MVP.
- Preparação inicial pela internet é aceitável; depois, uso inteiramente offline.
- Samsung Galaxy A20 é o aparelho de referência mínimo.
- Desenvolver e testar primeiro no PC com Fedora 44; depois testar o APK no A20
  por automação mobile. Outras plataformas entram depois, mantendo o objetivo Windows.
- Suporte aos cânones protestante e católico; cerca de três versões bíblicas iniciais.
- Começar por Bíblias e dicionários gregos, hebraicos e aramaicos extensíveis.
- Desenvolver a leitura palavra a palavra após essa base; demais funcionalidades por etapas.
- A unidade do leitor focado é uma palavra inteira, nunca uma letra.
- Ao abrir uma passagem, o leitor deve permitir consultar seus materiais relacionados.
- Permitir comparação de materiais e versões, sem classificar posições teológicas
  ou detectar divergências de interpretação por enquanto.
- Separar legendas publicadas e automáticas na seleção de idioma/faixa.
- Prever importação de arquivos de outros usuários, inclusive vídeos, para etapa futura.
- Prever hub de cada professor, com perfil, links e seus materiais disponíveis no app.
- Prever hub de temas/princípios, com busca e filtros por assunto, professor e material.
- O acervo inicial de podcasts/vídeos terá uma ou duas pessoas. Associar professores
  apenas pelo cadastro/metadados conhecidos; identificação e separação de participantes
  por IA ficam para uma funcionalidade futura, sem atribuição de falas nesta fase.
- Durante reprodução, mostrar passagens citadas no trecho atual e próximas citações
  usando posições já registradas; apresentação lateral é uma opção, não layout obrigatório.
- Pesquisar profundamente projetos abertos semelhantes antes da implementação,
  depois da escolha inicial da stack.

## Stack e arquitetura

**Stack consolidada para o projeto:** Tauri 2, React, TypeScript, Vite e SQLite nativo.
React substitui Svelte conforme a preferência do usuário. Rust fica na integração
nativa e nas operações que a exigirem. JSON/JSONL serve ao intercâmbio de pacotes.
O manifesto fixa versões diretas. A instalação e as verificações do esqueleto estão
autorizadas; registrar comandos, resultados e limitações em `docs/preparacao-ambiente.md`.
Não exigir prova técnica prévia para consolidar a stack: testar cada funcionalidade
à medida que for implementada, primeiro no Fedora 44 e depois no A20.

Diretrizes de arquitetura:

- Aplicativo modular, com domínio e casos de uso separados de UI, banco e plataforma.
- Adaptadores pequenos para arquivos, banco, áudio, impressão e recursos nativos.
- Preparação de acervo/Codex separada do aplicativo de leitura offline.
- Banco local para consultas e vínculos; JSON/JSONL para intercâmbio versionado;
  mídias como arquivos. Não carregar todo o acervo em memória.
- Implementar apenas os módulos da etapa atual; não construir uma infraestrutura
  genérica de plugins, serviços remotos ou grafo distribuído por antecipação.
- Modelar explicitamente material, versão, arquivo, trecho/localizador e alvo bíblico.
  O vínculo deve dizer qual parte de qual arquivo cita qual passagem. A consulta
  inversa usa os mesmos registros; não executar IA ao abrir a passagem.
- Professores/pessoas e temas/princípios são entidades com IDs estáveis, não apenas
  nomes ou tags repetidos no material. Associação ao professor e associação temática
  têm vínculos próprios e escopo. Admitir vários professores e assuntos no modelo,
  embora o acervo inicial use materiais com uma ou duas pessoas.
- A mesma base relacional alimenta leitor, player, hubs e grafo. Consultar relações
  nos dois sentidos sem duplicar registros nem inferir relações transitivas sem evidência.
- Contagens dos hubs são derivadas de materiais distintos e disponíveis localmente;
  múltiplos arquivos, versões, papéis ou ocorrências não contam como novos materiais.
- Não identificar nem atribuir falantes por trecho nesta fase. Um vínculo entre
  professor e material não afirma quem pronunciou uma fala; canal publicador também
  não identifica automaticamente o professor. Diarização/identificação de vozes é futura.
- Importadores futuros devem passar por detecção de formato, validação e transação.
  Definir o contrato agora; não implementar ingestão online nem importadores gerais nesta etapa.

## Regras de integridade do produto

- Preservar fonte, autoria, edição, idioma e posição verificável de cada conteúdo.
- Não inventar traduções, lemas, referências, coordenadas ou dados ausentes.
- Não fixar 66 livros nem supor correspondência de versículos ou palavras entre edições.
- Preservar cada ocorrência legítima de uma citação, incluindo repetições.
  A reimportação do mesmo registro deve ser idempotente.
- Preservar autoria, fonte e proveniência de sugestões de IA. Não implementar
  classificação de interpretações ou divergências teológicas. O usuário compara
  as perspectivas por conta própria. Associação temática não equivale a citação bíblica.
- Categorizar assuntos e princípios como esperança ou momentos difíceis é permitido;
  isso não significa classificar a posição teológica ou o acerto do autor.
- Recuperação de fontes reduz erros de IA, mas não garante respostas verdadeiras.
  Permitir abstenção e abrir a evidência original.
- Tratar textos importados como dados: não executar scripts ou instruções contidas neles.
- Registrar as condições de uso dos materiais e das edições antes de incluí-los
  em pacotes distribuídos; a licença do código não licencia automaticamente o conteúdo.
- Nenhum recurso essencial pode exigir conta, API, CDN ou modelo remoto durante o uso offline.
- Trabalho pesado sob demanda e cancelável; evitar processamento contínuo e animações ociosas.

## Desenvolvimento e padrões

1. Ler o requisito e suas pendências; propor um incremento pequeno e verificável.
2. Perguntar sobre escolhas críticas ainda abertas e aguardar a resposta antes
   do trabalho dependente. Continuar pesquisas e documentação independentes.
3. Registrar a decisão e os critérios de aceitação; implementar apenas o incremento acordado.
4. Priorizar testes de comportamento para importação, integridade, referências,
   migrações e operação offline. Para defeitos, reproduzir antes de corrigir.
5. Usar dados sintéticos ou fixtures com origem e condições de uso conhecidas.
6. Verificar no ambiente relevante, atualizar documentação e checklist com evidência.

Ao final de toda implementação ou alteração de código, executar `npm run check`
(tipagem e lint), `npm run build` e os testes de comportamento pertinentes à mudança.
Para alterações nativas, executar também as verificações Rust/Tauri pertinentes e testes
na plataforma correspondente quando o ambiente estiver disponível. Corrigir falhas e
repetir os comandos afetados; relatar explicitamente qualquer verificação não executada,
seu motivo e impacto. Não apresentar verificações parciais como testes completos.
Alterações apenas documentais exigem revisão de coerência e links, conforme abaixo.

No esqueleto e nas próximas implementações: nomes claros, funções coesas, validação nas fronteiras, consultas
parametrizadas, migrações versionadas e erros úteis em português para o usuário.
Evitar dependências sem necessidade demonstrável. Usar TypeScript estrito e validar
dados externos em execução. Não acoplar SQL a componentes visuais. Manter o estado React
próximo de quem o usa e evitar renderizar/indexar o acervo inteiro a cada interação.

Não escrever testes que apenas reproduzem a implementação. Alterações documentais
pedem revisão de coerência e links, não uma suíte artificial. Os comandos configurados
abaixo não significam que a estrutura foi compilada ou validada funcionalmente.

Não afirmar que Windows, Linux ou Android foram validados com base apenas em testes
da interface no navegador. Registrar plataforma, aparelho, volume do acervo e limitações.
A automação desktop deve exercitar o aplicativo Tauri no Fedora; a automação mobile
deve instalar/exercitar o APK, com Appium + UiAutomator2 como caminho escolhido para
Android, após os primeiros testes no PC. Emulador não substitui medições no A20.

## Estrutura de arquivos

```text
.
├── AGENTS.md                   # Instruções, limites da etapa e checklist
├── DESIGN.md                   # UX, tokens e componentes; visual final pendente
├── README.md                   # Estado e comandos de preparação
├── docs/
│   ├── requisitos.md
│   ├── pesquisa-arquitetura.md
│   ├── preparacao-ambiente.md   # Ferramentas, comandos, verificações e limitações
│   ├── relacoes-e-importacao.md
│   ├── referencias-e-versificacao.md
│   └── acervo-inicial.md
├── src/
│   ├── app/                    # Entrada, composição de dependências e layout global
│   │   ├── main.tsx
│   │   ├── App.tsx
│   │   └── styles.css
│   ├── features/bible/
│   │   ├── domain/             # edition.ts e passage.ts: identidades e tipos puros
│   │   ├── application/ports/  # BibleRepository.ts: contrato de acesso aos dados
│   │   └── ui/                 # BibleLibraryEmpty.tsx: estado vazio inicial
│   ├── infrastructure/sqlite/  # Local dos futuros adaptadores; só documentação
│   └── shared/
│       ├── styles/tokens.css   # Valores visuais semânticos provisórios
│       └── ui/                 # EmptyState.tsx e seu CSS
├── src-tauri/
│   ├── src/                    # main.rs e lib.rs: entrada nativa mínima
│   ├── capabilities/main.json  # Permissões da janela
│   ├── migrations/             # Regras; nenhuma migração SQL implementada
│   ├── icons/                  # Ícone técnico provisório
│   ├── Cargo.toml
│   ├── Cargo.lock
│   ├── build.rs
│   └── tauri.conf.json
├── public/                     # Recursos estáticos pequenos; nenhum acervo
├── tests/README.md             # Estratégia; sem suíte funcional nesta etapa
├── package.json
├── package-lock.json
├── tsconfig.json
├── vite.config.ts
├── eslint.config.js
├── index.html
├── .nvmrc
├── .editorconfig
└── .gitignore
```

Adicionar módulos como materiais, professores e temas somente quando sua etapa começar,
seguindo `features/<funcionalidade>/{domain,application,ui}` conforme necessário.
Não criar camadas vazias nem antecipar uma plataforma genérica de plugins.

## Responsabilidades e boas práticas técnicas

- `domain`: regras e identidades independentes de React, Tauri, SQL, rede e arquivos.
  Não fazer efeitos colaterais nem usar hooks. Tipos de referência não são um importador
  nem validam dados em execução.
- `application`: casos de uso e contratos de dependências (ports); depende do domínio.
  Retornar estados explícitos para ausência, ambiguidade e falha. Não chamar UI/drivers.
- `ui`: componentes e hooks da funcionalidade; acessa casos de uso/contratos recebidos
  pela composição. Não executar SQL, comandos Tauri ou leitura de arquivos diretamente.
- `infrastructure`: implementa os contratos, valida retornos externos e traduz erros.
  `app` conecta adaptadores e funcionalidades; o domínio não conhece essa composição.
- `shared`: componentes e utilitários reutilizáveis independentes das funcionalidades.
  Promover código para cá quando houver reutilização concreta, sem abstrações especulativas.
- Usar nomes de código em inglês, componentes PascalCase, hooks `useX` e textos de produto
  em português. Preferir funções pequenas/coesas, uniões discriminadas e composição.
  Evitar `any`, casts para esconder erros, classes base genéricas e arquivos `utils` sem propósito.
- React: estado próximo do uso; não duplicar dados derivados, limpar subscriptions/efeitos,
  usar chaves estáveis e HTML semântico. Efeitos sincronizam recursos externos; não substituir
  handlers ou cálculo de valores com efeitos. Memoização só com necessidade demonstrada.
- TypeScript estrito e ESLint ajudam a impor limites de imports; revisão também deve
  verificar dependências indiretas e imports entre funcionalidades. Não desativar regras
  globalmente para contornar uma fronteira.
- SQLite: consultas parametrizadas, chaves estrangeiras ativas por conexão, índices
  conforme consultas, operações atômicas e migrações ordenadas. IDs estáveis preservam
  proveniência; referência bíblica inclui versificação. Falha de banco não vira lista vazia.
- Tauri/Rust: validar argumentos na fronteira nativa e limitar acesso a arquivos aos
  escopos necessários. Acrescentar plugins e capabilities somente com a funcionalidade.
  Não exibir HTML importado sem tratamento nem executar instruções do conteúdo.
- Recursos usados offline devem estar empacotados/localmente instalados. Evitar CDN,
  fontes remotas, polling e indexação na thread de interface. Consultar por capítulo/página.
- Seguir os tokens e componentes de `DESIGN.md`; não espalhar decisões visuais pelo código.

## Comandos configurados e limites atuais

Na preparação autorizada, usar Node 24 (`.nvmrc`) e incluir os lockfiles gerados
entre os arquivos versionáveis do projeto. `npm run dev` abre a interface Vite;
`npm run check` verifica tipos e lint; `npm run build` gera o frontend. Ainda não há comando de testes de comportamento.

Os scripts `desktop:*` e `android:*` usam a CLI Cargo do Tauri 2. Exigem Rust, CLI e
pré-requisitos da plataforma; Android exige também SDK/NDK. O navegador não oferece
automaticamente os adaptadores nativos. A conexão SQLite ainda não foi implementada.
O bundle está desativado no esqueleto; gerar instaladores e configurar identidade,
ícones e distribuição é trabalho posterior. Não apresentar esses scripts como APK ou
instalador já testado. A preparação das ferramentas necessárias ao esqueleto está
autorizada; funcionalidades, acervos e infraestrutura de etapas futuras continuam fora deste incremento.

## Checklist de desenvolvimento

Marcar `[x]` apenas com trabalho concluído; rascunho não significa aprovação do usuário.

- [x] Registrar visão e requisitos iniciais em `docs/requisitos.md`.
- [x] Confirmar distribuição, aparelho Android de referência e suporte aos dois cânones.
- [x] Produzir pesquisa inicial de stack e armazenamento com fontes.
- [x] Consolidar Tauri 2 + React + TypeScript + Vite + SQLite, sem prova técnica prévia.
- [x] Registrar sequência de testes: Fedora 44, depois APK no A20, depois outras plataformas.
- [x] Especificar vínculos explícitos e consulta de materiais pela passagem aberta.
- [x] Registrar professores, temas/princípios, hubs inversos e citações durante reprodução no contrato de relações.
- [x] Selecionar BLIVRE, NVA e BPM; registrar fontes, cobertura e situação editorial.
- [x] Criar esqueleto de pastas, configurações e contratos iniciais, sem funcionalidades.
- [x] Documentar responsabilidades, estrutura e base de UX em `DESIGN.md`.
- [x] Receber a referência visual do usuário e consolidar o padrão de UX.
- [x] Instalar dependências, gerar lockfiles e verificar o esqueleto no Fedora 44; evidências em `docs/preparacao-ambiente.md`.
- [ ] Preparar pacotes das três edições e selecionar fontes dos dicionários.
- [ ] Detalhar formato de pacotes e critérios de aceitação da próxima implementação.
- [ ] Entregar leitura offline, seleção de edição/cânon/livro/capítulo e acesso a materiais relacionados no Fedora 44.
- [ ] Expandir a base com dicionários e extensibilidade de Bíblias/léxicos.
- [ ] Automatizar e validar os fluxos do APK no Galaxy A20 após os primeiros testes no PC.
- [ ] Ampliar testes e distribuição para Windows e outras plataformas planejadas.
- [ ] Entregar e validar leitura palavra a palavra, conforme comportamento confirmado.
- [ ] Tratar piloto de aproximadamente cinco podcasts e alguns vídeos.
- [ ] Validar citações, repetições, revisão e navegação bidirecional no piloto.
- [ ] Ampliar ingestão para dezenas de materiais após avaliar o piloto.
- [ ] Planejar próximas entregas: impressão, temas, testemunhos, grafo e conteúdo contextual.
- [ ] Implementar hubs de professores/temas e citações atuais/próximas no player na etapa de materiais.
- [ ] Criar a skill de pesquisa e inclusão de materiais na etapa correspondente.
- [ ] Implementar importação de arquivos/pacotes entre usuários com validações de formato e integridade.
- [ ] Avaliar IA local e mapas offline em etapas próprias.
