# The Bible System — instruções para agentes

**Escopo vigente desde 30/11/2026.** Materiais abre uma pasta do PC para assistir a uma gravação e exportar cortes verticais legendados durante a reprodução. Baixar mídia oferece vídeo ou somente áudio, com as faixas VTT disponíveis. A categorização por IA, a consulta por JSON e os vínculos de materiais descritos no histórico saíram do aplicativo. Ver [player e cortes](docs/cortes-verticais.md).

## Objetivo e estado atual

Aplicativo de estudo bíblico que relaciona passagens a materiais, idiomas originais,
contextos históricos e aplicações práticas. A orientação do produto é ajudar a
compreender a graça de Deus e de Jesus, com fontes consultáveis e uso offline.

O leitor offline da T03 é a base existente. A prioridade atual é buscar e consultar
conteúdos dos materiais, conforme a revisão de 11/11/2026. Não iniciar novas
funcionalidades ou baixar outros acervos antes de concluir as decisões e a pesquisa
previstas para a etapa correspondente. A preparação do esqueleto foi autorizada em
10/11/2026. O usuário pediu desenvolvimento incremental e participação nas escolhas críticas.

Leia [os requisitos](docs/requisitos.md) e, ao discutir tecnologia,
[a pesquisa de arquitetura](docs/pesquisas/pesquisa-arquitetura.md). Documentos e comunicação
em português brasileiro. Não tratar propostas nesses documentos como decisões aprovadas.
Para relações e importação futura, consultar [o contrato de dados](docs/relacoes-e-importacao.md).
As edições selecionadas e suas fontes estão em [acervo inicial](docs/acervo-inicial.md).
Consultar [DESIGN.md](DESIGN.md) para UX e [referências e versificação](docs/referencias-e-versificacao.md)
para a identidade das passagens. As referências visuais foram recebidas e a direção
inicial está registrada em `DESIGN.md`; tons e composições propostos aguardam avaliação visual.

## Execução do E02 autorizada em 10/11/2026

O usuário solicitou executar **E02 — Biblioteca e leitura offline**, começando pela
T02. Confirmou busca textual offline, ajuste de fonte e retomada automática no primeiro
leitor, com backup posterior; aprovou tons/composição da proposta visual e autorizou
explicitamente baixar e salvar os snapshots de BLIVRE, NVA e BPM para o E02.
Após a conferência da NVA, decidiu começar o leitor com BLIVRE e BPM e adiar a NVA.
Essa autorização atualiza os limites anteriores restritos ao esqueleto. Concluir
pesquisa, decisões e conferência dos pacotes da T02 antes da implementação dependente
na T03. A revisão de 11/11/2026 substitui o recorte anterior: manter BLIVRE como
base publicada, retirar a BPM do aplicativo e priorizar T08–T11. A preparação da
próxima tarefa ainda depende de autorização específica. Consultar [decisões de escopo](docs/decisoes-de-escopo.md).
Ver [primeiro leitor](docs/primeiro-leitor.md) e [pacote inicial](docs/pacote-biblico-inicial.md).

## Decisões confirmadas

- MVP instalável em Windows e Linux; APK Android também no MVP.
- Preparação inicial pela internet é aceitável; depois, uso inteiramente offline.
- Samsung Galaxy A20 é o aparelho de referência mínimo.
- Desenvolver e testar por incremento no PC com Fedora 44. A validação do APK no
  A20 por automação mobile é a última etapa do plano, após o núcleo e a leitura focada.
  Manter o objetivo Windows, sem declarar plataformas não testadas como validadas.
- Manter suporte aos cânones protestante e católico no modelo, com ausência de livros explícita.
- BLIVRE é a edição atual. Avaliar edições consolidadas, incluindo King James, na T13,
  depois da consulta de materiais; idioma e revisão exatos serão escolhidos nessa tarefa.
- Manter a leitura palavra a palavra do texto bíblico na T07, após o núcleo de materiais,
  com acesso ao contexto e aos materiais da passagem.
- A unidade do leitor focado é uma palavra inteira, nunca uma letra.
- Ao abrir uma passagem, o leitor deve permitir consultar seus materiais relacionados.
- Permitir comparação de materiais e versões, sem classificar posições teológicas
  ou detectar divergências de interpretação por enquanto.
- Separar legendas publicadas e automáticas na seleção de idioma/faixa.
- Prever adição de vídeos completos, inclusive arquivos de outros usuários, para
  reprodução offline. A escolha é opcional e deve informar o maior espaço ocupado;
  áudio e legendas continuam disponíveis como alternativa econômica.
- Prever hub de cada professor, com perfil, links e seus materiais disponíveis no app.
- Em 13/11/2026, o usuário retirou a categorização de Assuntos da skill e do aplicativo.
  Manter citações, contextos, relatos, professores e busca textual; não recriar temas ou aliases temáticos.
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
à medida que for implementada, no Fedora 44 durante os incrementos, e no A20 na etapa final do plano.

Diretrizes de arquitetura:

- Aplicativo modular, com domínio e casos de uso separados de UI, banco e plataforma.
- Adaptadores pequenos para arquivos, banco, áudio, impressão e recursos nativos.
- Obtenção de materiais integrada ao aplicativo por solicitação de 13/11/2026;
  núcleo Python reutilizado, transcrições novas somente em pt-BR. Preparação por
  Codex/categorização continua separada da consulta offline.
- Banco local para consultas e vínculos; JSON/JSONL para intercâmbio versionado;
  mídias como arquivos. Não carregar todo o acervo em memória.
- Implementar apenas os módulos da etapa atual; não construir uma infraestrutura
  genérica de plugins, serviços remotos ou grafo distribuído por antecipação.
- Modelar explicitamente material, versão, arquivo, trecho/localizador e alvo bíblico.
  O vínculo deve dizer qual parte de qual arquivo cita qual passagem. A consulta
  inversa usa os mesmos registros; não executar IA ao abrir a passagem.
- Professores/pessoas são entidades com IDs estáveis. A associação ao material tem
  vínculo próprio e origem conhecida. Admitir vários professores no modelo, embora
  o acervo inicial use materiais com uma ou duas pessoas.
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
- Não inventar traduções, referências, coordenadas ou dados ausentes.
- Não fixar 66 livros nem supor correspondência de versículos ou palavras entre edições.
- Preservar cada ocorrência legítima de uma citação, incluindo repetições.
  A reimportação do mesmo registro deve ser idempotente.
- Preservar autoria, fonte e proveniência de sugestões de IA. Não implementar
  classificação de interpretações ou divergências teológicas. O usuário compara
  as perspectivas por conta própria.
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
6. Verificar no ambiente relevante, registrar evidências e atualizar as tarefas e épicos
   de [docs/plano-implementacao.md](docs/plano-implementacao.md).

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
Android, por último na sequência do plano. Emulador não substitui medições no A20.

## Estrutura de referência do esqueleto

A árvore registra o ponto de partida do projeto. O leitor, o adaptador SQLite e os
testes adicionados na T03 estão descritos no [registro do Fedora](docs/leitor-offline-fedora.md).

```text
.
├── AGENTS.md                   # Instruções, limites da etapa e referência ao plano
├── DESIGN.md                   # UX, tokens e componentes; visual final pendente
├── README.md                   # Estado e comandos de preparação
├── docs/
│   ├── requisitos.md
│   ├── plano-implementacao.md   # Checklist único de épicos e tarefas
│   ├── pesquisas/pesquisa-arquitetura.md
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

Adicionar módulos como materiais e professores somente quando sua etapa começar,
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
`npm run check` verifica tipos e lint; `npm run build` gera o frontend. Os [testes da T03](docs/leitor-offline-fedora.md)
cobrem domínio, SQLite e o executável no Fedora.

Os scripts `desktop:*` e `android:*` usam a CLI Cargo do Tauri 2. Exigem Rust, CLI e
pré-requisitos da plataforma; Android exige também SDK/NDK. A integração SQLite
do leitor roda no Tauri. O bundle está desativado. Gerar instaladores e configurar identidade,
ícones e distribuição é trabalho posterior. Não apresentar esses scripts como APK ou
instalador já testado. A preparação das ferramentas necessárias ao esqueleto está
autorizada; funcionalidades, acervos e infraestrutura de etapas futuras continuam fora deste incremento.

## Plano de implementação e acompanhamento

O checklist único de épicos e tarefas está em [docs/plano-implementacao.md](docs/plano-implementacao.md).
A IA deve ler esse plano e os documentos da tarefa antes de iniciar cada incremento.

Ao terminar uma tarefa de um épico, pare e informe ao usuário o que foi entregue,
como foi verificado e quais pendências ficaram. Em seguida, peça autorização explícita
para fazer o commit e o push daquela tarefa. Aguarde a resposta e, após a autorização,
faça e verifique o commit e o push antes de iniciar a tarefa seguinte. Quando o usuário
já tiver autorizado explicitamente o commit e o push da tarefa concluída, use essa
confirmação. A autorização vale apenas para a tarefa indicada.

Ao final de toda implementação, incluir na resposta ao usuário o comando exato,
pronto para copiar, para abrir o aplicativo e testar manualmente a entrega na
plataforma disponível. Informar o diretório de execução, preferencialmente com
`cd` no próprio bloco, e indicar brevemente onde acessar o recurso implementado.
Se for necessário compilar, instalar ou preparar o ambiente antes de abrir,
incluir esses comandos e explicitar limitações. Não apresentar o servidor Vite
como equivalente ao aplicativo Tauri para testar recursos nativos ou offline.

Ao encerrar o trabalho, atualizar sempre as tarefas afetadas nesse arquivo: marcar `[x]`
somente com todos os requisitos em bullets cumpridos e verificações aplicáveis concluídas;
registrar a evidência na documentação da entrega. Os bullets são requisitos da tarefa,
sem checkboxes próprios. Trabalho parcial ou bloqueado permanece `[ ]`, com nota curta.
Marcar um épico `[x]` somente quando todas as suas tarefas estiverem concluídas.
Preservar os IDs e não manter outro checklist de progresso no `AGENTS.md` ou nos requisitos.
A presença de uma tarefa no plano não substitui a autorização da etapa nem aprova decisões pendentes.
