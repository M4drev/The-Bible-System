# Acervo bíblico atual

> Registro histórico. O [escopo vigente](../escopo.md) orienta o trabalho atual.

Atualizado em 11/11/2026. O aplicativo distribui somente **Bíblia Livre — BLIVRE**,
edição Textus Receptus identificada como 2018 no eBible (`porbr2018`), com 66 livros.
Seu estado editorial é publicado; isso não equivale a uma auditoria integral da tradução.
A consulta de materiais é a prioridade. Novas edições consolidadas entram na T13,
posteriormente, incluindo a avaliação da família King James solicitada pelo usuário.
Idioma, revisão e versão exata serão confirmados nessa tarefa, sem compra ou download agora.

## Fonte, condições e pacote ativo

- [Fonte eBible](https://ebible.org/porbr2018/) e [créditos da edição](https://ebible.org/porbr2018/copyright.htm).
- Original [USFX](../../content/sources/porbr2018_usfx.zip), 1.542.519 bytes,
  SHA-256 `cf13631e6f9f1378d2298d300862d38dfa5bce02deef1eeb1c5006c1c5084597`.
- [Manifesto](../../content/packages/blivre/manifest.json): 66 livros, 1.189 capítulos,
  31.102 unidades de verso e 1.456 notas. Créditos e aviso de origem disponíveis offline.
- O snapshot declara **CC BY 4.0**; preservar a atribuição a Diego Santos, Mario Sérgio
  e Marco Teles, edição Textus Receptus de fevereiro de 2018. A licença do código não
  concede direitos sobre outros conteúdos.
- Preparação reproduzível em [prepare_initial_bibles.py](../../tools/prepare_initial_bibles.py),
  com o original fixado e sem rede. A receita atual gera somente BLIVRE.

## Cânones e cobertura

O modelo continua admitindo os perfis protestante e católico. Selecionar o perfil
católico em BLIVRE não cria os livros ausentes: Tobit, Judite, Sabedoria, Eclesiástico,
Baruc e 1/2 Macabeus ficam indisponíveis. Não misturar traduções para preencher lacunas.
Uma edição consolidada com essa cobertura é uma decisão da T13.

Os perfis são [mapeamentos de livros](../../content/packages/blivre/canon-profiles.json),
sem equivalência implícita entre versificações. A identidade inclui snapshot, sistema
de versificação e referência. Não fixar 66 como limite do código.

## Snapshots e conferência T02

Esta seção preserva as evidências históricas da preparação; não é o catálogo do app.

| Fonte histórica | Situação atual |
| --- | --- |
| BPM (`porbrbsl`) | Retirada do aplicativo por ser rascunho em revisão. O [pacote arquivado](../../content/archive/bpm/manifest.json) e o [original USFX](../../content/sources/porbrbsl_usfx.zip) permanecem para rastreabilidade e teste da remoção em bancos existentes; não entram no executável distribuído. |
| NVA | Continua adiada, sem pacote no app. Os originais e [revisões/hashes](../../content/sources/nva-snapshots.json) foram preservados. |

A BPM arquivada declara domínio público, cobre 81 entradas, 1.402 capítulos,
38.058 unidades de verso e 2.315 notas; 29 unidades contêm só nota. SHA-256 do original:
`0e9e168ae34e8a38b98c21186706de04f76013597a5a311b461abc2afe3d2df2`.
Seu antigo perfil católico tinha 73 entradas, com `ESG` e `DAG` como variantes integrais
em lugar de Ester/Daniel. Isso é histórico, sem declarar aprovação eclesiástica.

A inspeção da NVA encontrou título isolado e lacuna em `2SA/17/05.txt`, rótulos
repetidos/vazios e marcadores sem espaço. A [página do projeto para 2 Samuel 17](https://biblianva.com.br/apenastextoptbr/2sa/17/)
confirmava o salto de 4 para 8 durante a conferência. Não corrigir esses dados com
outra tradução ou IA. Os 66 avisos de origem declaravam CC BY-SA 4.0 e indicavam
tradutores por livro; não há pacote aprovado para o aplicativo.

A migração atual retira do banco as edições declaradas como rascunho, inclusive seus
textos, notas, perfis e entradas FTS. Preserva a preferência original: se a passagem
salva pertencia à edição retirada, o app informa sua indisponibilidade e pede nova
seleção. O tamanho da fonte é mantido. Evidências em [decisões de escopo](decisoes-de-escopo.md).
