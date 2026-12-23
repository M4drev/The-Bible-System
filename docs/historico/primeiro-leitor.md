# Primeiro leitor offline — E02/T02

> Registro histórico. O [escopo vigente](../escopo.md) orienta o trabalho atual.

> Registro histórico da entrega T02/T03. Desde a revisão de 11/11/2026, o app usa
> somente BLIVRE; o pacote BPM está arquivado e não é distribuído. Consulte o
> [acervo atual](acervo-inicial.md) e o [plano vigente](../planejamento/plano.md).

Data: 10/11/2026. O usuário solicitou executar o E02 e confirmou na conversa:

- Incluir busca textual offline, ajuste de fonte e retomada automática; adiar backup.
- Aprovar tons bege/azul/grafite e composição com leitura central e materiais à direita.
- Autorizar explicitamente baixar e salvar snapshots de BLIVRE, NVA e BPM para o E02.
- Começar com BLIVRE/BPM e adiar a NVA após [falhas verificadas na fonte](acervo-inicial.md#snapshots-e-conferência-t02).

A [proposta visual](design/leitor-proposta.png) é documentação; não demonstra um leitor
implementado, acervo instalado ou validação no Fedora/A20. O [plano](plano-implementacao.md)
permanece como checklist único. A implementação está documentada no [registro da T03](../engenharia/evidencias/leitor-offline-fedora.md).

## Recorte

| Área | Comportamento da primeira entrega |
| --- | --- |
| Biblioteca | BLIVRE e BPM, pacotes locais preparados no PC; créditos e licenças acessíveis offline; BPM marcada como rascunho em revisão. |
| Navegação | Consultar um capítulo por vez; selecionar edição/cânon/livro/capítulo; anterior/próximo seguem ordem e cobertura reais. |
| Busca | Textual, na edição e no cânon selecionados; resultados por versículo abrem o capítulo e o alvo. |
| Fonte | A−/A+, tamanho salvo localmente; proposta de 20 CSS px iniciais, faixa 16–32 em passos de 2. Família serifada local para leitura e fonte do sistema para UI; sem download. |
| Retomada | Última edição/snapshot, cânon, livro e capítulo carregados com sucesso e tamanho de leitura. Reabre o capítulo; não promete posição exata de rolagem. |
| Materiais | Acesso contextual e estado vazio verdadeiro, sem construir antecipadamente player/hubs ou inventar vínculos. |
| Backup | Adiado; não há exportação, sincronização ou recuperação entre dispositivos nesta entrega. |

Detalhes de engenharia deste documento são propostas a ajustar pelos testes, sem
alterar as decisões críticas aprovadas. Na primeira abertura, pedir o cânon, sem
inferir a tradição do usuário. A imagem usa o perfil protestante como exemplo.
BLIVRE é a edição padrão proposta; livro ausente oferece troca explícita de edição.
Não misturar textos para completar um perfil. Nas extremidades, anterior/próximo
ficam desabilitados. Capítulo declarado mas ausente é falha de integridade.

Trocar cânon reorganiza os livros; se a passagem não pertencer ao novo perfil,
explicar e pedir outro livro. Entre edições, preservar referência apenas com mesma
versificação verificada ou mapeamento explícito. Caso contrário, manter a origem
visível e permitir escolher outra passagem sem afirmar equivalência numérica.
Distinguir ausência, correspondência desconhecida/ambígua e falha operacional.

## Busca e persistência

Proposta: termos inteiros sem diferenciar caixa/acentos; vários termos exigem presença
no mesmo verso, em qualquer ordem. Pontuação separa termos. Não incluir stemming,
sinônimos, semântica, morfologia ou operadores FTS. Não pesquisar notas como texto bíblico.

Executar ao enviar o formulário, não por tecla; limite proposto de 200 caracteres e
mensagem para entrada sem termos. Paginar 20 resultados em ordem do perfil, capítulo e
ordinal, com desempate estável. Exibir edição, referência e texto original; índice
normalizado não altera a fonte. Voltar da passagem conserva os resultados na sessão;
não persistir histórico de buscas.

FTS5 é candidato ao índice; verificar na compilação nativa do app. Ausência da extensão
exige corrigir a integração, sem simular resultados ou varrer corpus na UI. SQL deve
ser parametrizado e a expressão FTS construída tratando termos como dados.

Salvar retomada após navegação/tamanho confirmados, sem escrita contínua por rolagem.
Não salvar uma passagem que falhou. Identificar snapshot; pacote removido ou referência
inválida exige mensagem e escolha de edição disponível. Separar preferências do conteúdo
substituível. Falha de persistência não pode ser apresentada como salvamento concluído.

## Aceitação da T03

| Cenário | Evidência exigida no Fedora 44 |
| --- | --- |
| Instalação | Validar schema/hashes/cobertura/FKs; transação com índice; reimportação idempotente; corrupção, conflito e interrupção preservam a biblioteca anterior. |
| Leitura | Capítulos das duas edições iniciais, limites de navegação, ambos os perfis, livro ausente, origem e aviso BPM. |
| Referências | Mesma versificação, mapeamento 1:N/N:1, ausência, desconhecido e ambiguidade, sem equivalência por números iguais. |
| Busca | Caixa/acentos, termos, pontuação, vazio, zero resultados, paginação, filtros de edição/cânon, abertura do alvo, operadores tratados como dados e falha distinta de vazio. |
| Retomada | Encerrar/reabrir; recuperar capítulo/tamanho; preferência inválida e pacote indisponível sem troca silenciosa de contexto. |
| Materiais | Abrir/fechar acesso contextual mantendo leitura; estado vazio sem requisição remota. |
| Offline | Executável com frontend empacotado, sem Vite; isolar rede do processo, encerrar/reabrir, navegar/buscar/retomar/abrir créditos. Registrar método de isolamento. |
| Acessibilidade | Teclado, foco, nomes, contraste, zoom/refluxo e áreas de toque nos estados relevantes. |
| Desempenho | Hardware/build, corpus/bytes/contagens, tempos de abertura/capítulo/busca e memória; registrar metodologia sem inventar metas aprovadas. |

WebdriverIO deve exercitar o executável Tauri e dados reais locais; mocks no navegador
não comprovam persistência nativa. Complementar com testes de domínio/fronteiras e
SQLite. Android/A20 e Windows continuam nas tarefas próprias. Após mudanças de código,
executar check/build npm, verificações Rust e testes pertinentes; relatar qualquer
verificação omitida. Alteração documental exige coerência e links, sem suíte artificial.
