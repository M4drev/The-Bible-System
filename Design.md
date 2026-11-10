# The Bible System — UX e design

## Estado e referência visual

Base de orientação para o desenvolvimento futuro. O padrão visual será enviado pelo
usuário e ainda não está consolidado. O esqueleto usa valores neutros provisórios;
cores, fontes, ícones e composição atuais não representam aprovação visual.
A imagem enviada sobre `AGENTS.md` é uma observação documental, não uma referência de UX.

Ao receber a referência, registrar aqui sua origem, os padrões aprovados, os tokens
correspondentes e os ajustes necessários para desktop e Android. Mudanças críticas
de fluxo devem ser discutidas com o usuário antes da implementação dependente.

## Princípios de experiência

- Priorizar a leitura e a compreensão. Ações comuns devem ter rótulos familiares:
  Bíblia, edição, livro, capítulo e materiais relacionados. Evitar terminologia técnica.
- Permitir retomar o contexto ao abrir/fechar materiais ou trocar de edição. O
  comportamento de persistência será definido na implementação, sem prometer salvamento inexistente.
- Diferenciar conteúdo instalado, ausente e indisponível naquela edição. Explicar
  erros e oferecer recuperação quando houver ação real disponível.
- Manter acesso aos materiais relacionados à passagem aberta. Em desktop, painel
  lateral é uma possibilidade; no celular, uma seção/painel acessível sem perder a leitura.
  A composição final depende da referência visual e dos testes de uso.
- Exibir fonte, professor, localização do trecho e disponibilidade quando relevante.
  Rótulos de confiança indicam a situação do vínculo, sem classificar interpretações teológicas.
- Não exigir conta ou conexão durante leitura do acervo instalado. Ações que abrem
  links externos devem ser reconhecíveis; preparação online ocorre em fluxo próprio.
- Não colocar funcionalidades futuras como botões que aparentam funcionar.

## Tokens

Fonte atual dos valores: `src/shared/styles/tokens.css`. Usar propriedades CSS semânticas
nos componentes; concentrar futuras alterações de tema nesse arquivo.

| Grupo | Tokens existentes / regra |
| --- | --- |
| Cores | `--color-background`, `--color-surface`, `--color-text-primary`, `--color-text-secondary`, `--color-border`, `--color-link`, `--color-focus` |
| Tipografia | `--font-family-ui`, `--font-family-reading`, `--font-size-body`, `--font-size-heading`, `--font-size-reading`, `--font-weight-semibold` |
| Entrelinhas | `--line-height-ui`, `--line-height-heading`, `--line-height-reading` |
| Espaçamento | `--space-1` a `--space-6`: 0,25; 0,5; 0,75; 1; 1,5; 2 rem, provisórios |
| Forma e largura | `--radius-surface`, `--content-max-width`, `--reading-max-width` |
| Interação | `--control-min-height`, `--focus-ring-width`, `--focus-ring-offset` |

Há valores provisórios claros e escuros por preferência do sistema. Controle manual
de tema é futuro. Adicionar tokens de estado (erro, aviso, sucesso) e camadas somente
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
- Leitura palavra a palavra apresentará palavras inteiras; controles e interação com
  traduções serão definidos em etapa própria. Não implementar avanço letra a letra.
- Respeitar `prefers-reduced-motion`; evitar movimento contínuo e reprodução automática.
  Carregamento e processamento não devem bloquear seleção ou navegação do texto.

## Componentes futuros de conteúdo

Quando essas funcionalidades entrarem em desenvolvimento:

- Materiais relacionados mostram passagem, trecho/tempo e origem. Repetições legítimas
  continuam acessíveis; agrupamento visual não pode apagar ocorrências.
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
testar primeiro no Fedora 44 e depois no Galaxy A20, conforme a etapa autorizada.
Essas diretrizes não significam certificação de acessibilidade ou medição já realizada.

Referências: [contraste WCAG](https://www.w3.org/WAI/WCAG22/Understanding/contrast-minimum.html)
e [tamanho de alvo WCAG](https://www.w3.org/WAI/WCAG22/Understanding/target-size-minimum.html).
