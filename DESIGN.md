# The Bible System — UX e design

## Estado e referências visuais

Direção visual inicial definida com o usuário em 10/11/2026 a partir de duas imagens
enviadas na conversa. Esta etapa registra o design; não altera a interface ou os tokens
CSS do esqueleto. A composição das telas e os valores finais serão avaliados no primeiro
teste visual, antes da implementação dependente de escolhas críticas de fluxo.

- **Referência 1 — aplicativo de saúde em fundo bege:** aproveitar a base quente,
  os cards arredondados, os botões compactos, os ícones de contorno e o contraste com
  elementos pretos. Nas áreas de destaque que usam rosa, usar azul no projeto.
- **Referência 2 — menu lateral escuro:** aproveitar a organização em grupos, a
  hierarquia entre títulos e itens, o alinhamento entre ícones e rótulos e a indicação
  clara do item selecionado. O grafite inspira áreas de navegação e contraste.

As imagens orientam a linguagem dos elementos, sem determinar as funcionalidades ou
exigir reprodução dos layouts. O gráfico circular, a pontuação de saúde e os ícones
médicos não fazem parte da proposta do aplicativo bíblico.

### Personalidade e equilíbrio

Interface acolhedora pela base bege, mas sóbria, firme e organizada. O azul deve ter
presença e o preto deve sustentar títulos, texto e controles. Evitar aparência suave
demais: contraste fraco, excesso de tons pastel, sombras difusas, formas infladas,
arredondamento em tudo ou grandes áreas decorativas sem função.

Usar poucos planos bem definidos, alinhamentos precisos e hierarquia tipográfica
marcada. Cards arredondados convivem com listas e áreas de leitura mais discretas.
A leitura bíblica deve ocupar o centro da atenção, com espaço confortável e controles
fáceis de reconhecer.

### Paleta inicial para teste

**Confirmado:** bege predominante no fundo, azul como destaque no lugar do rosa,
preto para contraste e poucas cores complementares com função clara. Os códigos
abaixo são propostas iniciais, não uma amostragem exata das imagens nem valores
já aprovados ou aplicados ao código.

| Papel | Tom proposto | Uso |
| --- | --- | --- |
| Fundo predominante | Bege quente `#F8F2E3` | Fundo geral e área de leitura; deve dominar a composição. |
| Superfície | Marfim `#FFFBF2` | Cards, campos e painéis que precisam se separar do fundo. |
| Texto e controles fortes | Quase preto `#1D1D1B` | Texto principal, títulos, ícones e botões de contraste. |
| Navegação escura | Grafite `#242426` | Possível menu lateral ou barra compacta de navegação. |
| Destaque principal | Azul `#245BC7` | Ação principal, links e indicação de seleção. |
| Destaque de superfície | Azul claro `#DCE7FA` | Cards de destaque e fundos de seleção, com texto escuro. |
| Texto secundário | Cinza quente `#605D55` | Metadados e rótulos auxiliares. |
| Divisórias | Bege acinzentado `#D8D0C0` | Bordas e separação discreta de áreas. |

O azul claro entra pontualmente, acompanhado de azul mais firme e preto; não deve
transformar toda a interface em uma composição pastel. Botões azuis podem usar texto
marfim, e superfícies escuras usam texto claro, sempre com contraste verificado.
Evitar competir com várias cores de destaque na mesma tela.

Cores adicionais ficam restritas a significados necessários: verde discreto para
sucesso, âmbar para aviso e vermelho para erro, sempre acompanhados de texto ou ícone.
Seus tons serão definidos quando esses estados forem desenhados. Professores, temas,
versões e materiais não recebem automaticamente uma cor diferente para cada item.

### Formas, ícones e tipografia

- Cards com cantos arredondados moderados: proposta de 16–20 px. Campos e itens de
  menu podem usar 8–12 px. Reservar formato de cápsula para botões curtos ou filtros
  que se beneficiem dele; não aplicar a todas as superfícies.
- Preferir superfícies planas, bordas finas e sombras leves apenas quando explicarem
  sobreposição. Evitar gradientes decorativos, brilho e efeito de relevo macio.
- Ícones de contorno simples, com espessura consistente e tamanho inicial de 20–24 px.
  Usar símbolos reconhecíveis para Bíblia, biblioteca, busca e configurações, conforme
  cada funcionalidade existir. Ícone pequeno não reduz a área de toque do controle.
- Ícones normalmente em preto/grafite; em navegação escura, claros. Azul marca estados
  ativos. Discos coloridos atrás de cada ícone não são um padrão obrigatório.
- Interface com fonte sem serifa, títulos firmes e pesos médio/seminegrito. A família
  da fonte de leitura será testada pela legibilidade de textos longos e dos idiomas
  originais; não foi escolhida uma fonte definitiva.
- Espaçamento regular e densidade moderada: respiro entre seções, proximidade entre
  rótulo e conteúdo e metadados legíveis, sem grandes vazios decorativos.

### Composição em desktop e Android

No desktop, testar navegação lateral grafite inspirada na referência 2, com grupos
claros e itens contendo ícone e rótulo. O item ativo pode combinar uma superfície
mais clara no menu com um indicador azul. O conteúdo principal permanece bege,
preservando sua predominância. A lista real de destinos acompanha as etapas do produto.

No Android, adaptar a navegação ao espaço disponível, podendo testar barra inferior
escura com poucos destinos e ícones acompanhados de rótulos. A quantidade de itens e
as ações serão definidas ao desenhar o fluxo. Um botão central elevado como o da
referência 1 só deve ser considerado se houver uma ação recorrente que o justifique.

Cards de materiais e áreas de destaque podem usar marfim ou azul claro. Botões pretos
e azuis estabelecem hierarquia conforme o contexto; evitar várias ações com o mesmo
peso visual. O texto bíblico fica em uma área contínua bege, sem encapsular cada
versículo em um card. O acesso a materiais relacionados deve ser visível sem disputar
atenção com a leitura.

### Critérios para avaliar o primeiro teste visual

- O bege predomina; o azul é o destaque reconhecível e o preto dá firmeza à composição.
- Há poucos acentos cromáticos e nenhum uso decorativo recorrente do rosa da referência.
- Cards arredondados e ícones consistentes mantêm o aspecto sóbrio solicitado.
- A navegação apresenta grupos, rótulos e seleção claros, adaptados a cada dispositivo.
- Leitura, contraste, foco e áreas de toque continuam claros em todos os estados.

A direção geral está registrada; tons, medidas e composições propostos ainda precisam
de avaliação visual. Isso não representa aprovação de telas ou validação no Fedora/A20.

## Aprovação da proposta T02 — 10/11/2026

O usuário aprovou os tons e a composição da [proposta visual](docs/design/leitor-proposta.png),
cujo [SVG editável](docs/design/leitor-proposta.svg) fica junto à imagem. Usar a paleta
bege/marfim/azul/grafite proposta acima, leitura central e painel de materiais à direita
quando houver espaço. Em largura estreita, controles em duas linhas e materiais em
área recolhível. A−/A+, busca textual offline e retomada integram o [primeiro leitor](docs/primeiro-leitor.md).

Essa aprovação atualiza as pendências de tons/composição descritas nas seções anteriores.
A quantidade de edições na imagem é ilustrativa; o recorte aprovado agora é BLIVRE/BPM.
A imagem é uma proposta estática; não demonstra funcionalidades, corpus instalado ou
execução em dispositivo. A amostra textual é BLIVRE, Gênesis 1:1, conforme
[eBible](https://ebible.org/Scriptures/details.php?id=porbr2018), com crédito a Diego
Santos, Mario Sérgio e Marco Teles, edição Textus Receptus de 2018, CC BY 4.0.
Linhas cinza são espaços de diagramação. Fontes usadas no desenho são locais e não
foram adicionadas ao aplicativo. Tamanhos finais, foco, estados e contraste serão
verificados na implementação. A adaptação estreita não substitui teste do APK/A20.

## Princípios de experiência

- Priorizar a leitura e a compreensão. Ações comuns devem ter rótulos familiares:
  Bíblia, edição, livro, capítulo e materiais relacionados. Evitar terminologia técnica.
- Permitir retomar o contexto ao abrir/fechar materiais ou trocar de edição. O
  comportamento de persistência será definido na implementação, sem prometer salvamento inexistente.
- Diferenciar conteúdo instalado, ausente e indisponível naquela edição. Explicar
  erros e oferecer recuperação quando houver ação real disponível.
- Manter acesso aos materiais relacionados à passagem aberta. Em desktop, painel
  lateral é uma possibilidade; no celular, uma seção/painel acessível sem perder a leitura.
  A composição final seguirá a direção acima e os testes de uso.
- Exibir fonte, professor, localização do trecho e disponibilidade quando relevante.
  Rótulos de confiança indicam a situação do vínculo, sem classificar interpretações teológicas.
- Não exigir conta ou conexão durante leitura do acervo instalado. Ações que abrem
  links externos devem ser reconhecíveis; preparação online ocorre em fluxo próprio.
- Não colocar funcionalidades futuras como botões que aparentam funcionar.

## Tokens

O arquivo `src/shared/styles/tokens.css` define a paleta aplicada ao primeiro leitor.
Usar propriedades CSS semânticas nos componentes e concentrar alterações de tema nesse arquivo.

| Grupo | Tokens existentes / regra |
| --- | --- |
| Cores | `--color-background`, `--color-surface`, `--color-text-primary`, `--color-text-secondary`, `--color-border`, `--color-link`, `--color-focus` |
| Tipografia | `--font-family-ui`, `--font-family-reading`, `--font-size-body`, `--font-size-heading`, `--font-size-reading`, `--font-weight-semibold` |
| Entrelinhas | `--line-height-ui`, `--line-height-heading`, `--line-height-reading` |
| Espaçamento | `--space-1` a `--space-6`: 0,25; 0,5; 0,75; 1; 1,5; 2 rem, provisórios |
| Forma e largura | `--radius-surface`, `--content-max-width`, `--reading-max-width` |
| Interação | `--control-min-height`, `--focus-ring-width`, `--focus-ring-offset` |

A T03 aplica a base bege e a navegação grafite também sob preferência de sistema
escura. Tema escuro completo e controle manual de tema ficam para depois.
Adicionar tokens de estado (erro, aviso, sucesso) e camadas somente
quando necessários; não reutilizar uma cor por acaso quando o significado é diferente.
Evitar cores e medidas arbitrárias repetidas. Breakpoints devem responder ao conteúdo
e ao espaço disponível; não associar cada breakpoint a uma marca de aparelho.

## Componentes e separação

- `shared/ui`: primitivas acessíveis e reutilizáveis, sem conhecimento da Bíblia,
  banco ou plataforma. `EmptyState` é a primeira; botões/campos/painéis virão conforme uso real.
- `features/*/ui`: composição específica do domínio. Seletores bíblicos e itens de
  citação pertencem às funcionalidades; não transformar tudo em componente genérico.
- `app`: layout global, entrada e composição. Estilos globais não devem conter regras
  específicas de todos os módulos.
- Contratos de componentes devem ter props claras, estados explícitos e eventos
  sem efeitos ocultos. Preferir HTML nativo antes de recriar controles com ARIA.
- Implementar estados pertinentes: carregando, vazio, erro, sucesso, foco e desabilitado.
  Mensagens de falha devem dizer o ocorrido e o próximo passo disponível.

## Leitura, acessibilidade e adaptação

- Navegação completa por teclado, ordem de foco coerente, foco visível e link de salto
  ao conteúdo. Diálogos futuros devem gerenciar foco e permitir fechamento previsível.
- Usar hierarquia de títulos, labels visíveis e nomes acessíveis nos ícones de ação.
  Não depender apenas de cor, hover, gestos escondidos ou tooltip para explicar ações.
- Como objetivo, atender WCAG 2.2 AA: contraste mínimo de texto comum 4,5:1 e texto
  grande 3:1. Verificar os estados e temas efetivamente implementados.
- Meta do projeto para alvos de toque principais: pelo menos 44 × 44 CSS px com
  espaçamento adequado. É uma escolha de conforto; o critério AA de tamanho mínimo
  da WCAG 2.2 usa 24 CSS px e prevê exceções.
- Usar unidades relativas e permitir ampliação do texto/refluxo. A largura de leitura
  provisória é 65ch; não fixar alturas que cortem versos ou conteúdo traduzido.
- Preservar acentos e sinais dos idiomas originais. Preparar `lang`, `dir` e propriedades
  CSS lógicas para hebraico/aramaico RTL; referências e números podem exigir isolamento bidi.
  Fontes necessárias devem funcionar offline e ter licença de distribuição verificada.
- Leitura palavra a palavra apresentará palavras inteiras do texto bíblico; controles
  e retorno ao contexto serão definidos na T07. Não implementar avanço letra a letra.
- Respeitar `prefers-reduced-motion`; evitar movimento contínuo e reprodução automática.
  Carregamento e processamento não devem bloquear seleção ou navegação do texto.

## Componentes futuros de conteúdo

Quando essas funcionalidades entrarem em desenvolvimento:

- Materiais relacionados mostram passagem, trecho/tempo e origem. Repetições legítimas
  continuam acessíveis; agrupamento visual não pode apagar ocorrências.
- Conforme a [categorização confirmada em 12/11/2026](docs/categorizacao-materiais.md),
  abrir em Todos, agrupar por material/contexto e apresentar explicações antes de
  menções breves. Oferecer filtros de Explicações e aplicações, Menções breves,
  Relatos e testemunhos e Relacionados; Leituras bíblicas não é um filtro próprio.
- Abrir a fala contínua completa resolvida da faixa VTT, com marcações para relatos,
  referências internas e retomadas. A mesma faixa fornece a transcrição sincronizada.
  Destacar a passagem consultada e recolher as demais em uma área expansível.
- Relacionados distingue referências de apoio de correspondências candidatas,
  somente quando sustentadas pela transcrição. Inferência não aparece como endereço
  pronunciado ou citação confirmada. Relatos permanecem no contexto de aprendizagem.
- Conferência de referência é uma ação discreta, acessível e opcional; permitir
  aprovar, indicar que não corresponde e rever/desfazer. Mostrar “Aprovado por você”
  como feedback pessoal do vínculo, sem avaliar a interpretação ou alterar a fonte.
- O player mostra citações atuais e próximas com base em dados registrados. Associação
  do professor ao material não atribui automaticamente uma fala a ele.
- Hubs de professor/tema usam os mesmos vínculos e contagens de materiais distintos.
- Seleção de legendas informa idioma e origem: publicada, automática e, quando houver,
  tradução automática identificada separadamente.
- Comparação apresenta versões/fontes de forma legível e deixa a avaliação ao usuário.
- Impressão futura deve ter estilos próprios: texto legível, referências e créditos,
  quebras de página cuidadosas e controles de navegação removidos da saída impressa.

## Desempenho e revisão

Carregar conteúdo conforme necessário; listas grandes serão paginadas ou virtualizadas
quando medições justificarem. Evitar animações ociosas, polling, filtros pesados por
tecla e renderização integral do acervo. Tema escuro sozinho não garante economia de bateria.

Em cada incremento visual, revisar teclado, foco, contraste, ampliação e estados;
testar no Fedora 44 por incremento; a validação do APK no Galaxy A20 fica na etapa final do plano.
Essas diretrizes não significam certificação de acessibilidade ou medição já realizada.

Referências: [contraste WCAG](https://www.w3.org/WAI/WCAG22/Understanding/contrast-minimum.html)
e [tamanho de alvo WCAG](https://www.w3.org/WAI/WCAG22/Understanding/target-size-minimum.html).
