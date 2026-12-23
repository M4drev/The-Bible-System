# Leitor BLIVRE

Escolha o cânon, livro e capítulo na **Bíblia**. A leitura, a busca textual, o ajuste de fonte, os créditos e a retomada da última passagem funcionam com o banco local. O aplicativo instala a edição empacotada no SQLite.

## Dados a preservar

- A edição publicada é a Bíblia Livre, Textus Receptus, snapshot eBible de 2018. A licença CC BY 4.0 exige atribuição a Diego Santos, Mario Sérgio e Marco Teles. Mantenha os créditos e a origem disponíveis offline. [Fonte e condições](https://ebible.org/porbr2018/copyright.htm) e [manifesto local](../../content/packages/blivre/manifest.json).
- O leitor admite perfis protestante e católico. Exiba a cobertura da edição, incluindo livros ausentes. Identifique a passagem por edição, snapshot, versificação e referência. Evite equivalências por mera coincidência numérica. [Perfis de livros](../../content/packages/blivre/canon-profiles.json).
- A migração de instalações antigas retira edições em rascunho e preserva as preferências. Se a última passagem ficou indisponível, informe isso e permita outra seleção. [Verificação da migração](../historico/decisoes-de-escopo.md#verificação-desta-revisão).

Ao mudar o leitor, execute as [suítes de domínio, SQLite e Tauri](../engenharia/ambiente.md#verificar-uma-mudança). Para investigar dados de origem, consulte o [contrato do pacote](../historico/pacote-biblico-inicial.md), a [versificação](../historico/referencias-e-versificacao.md) e a [conferência dos snapshots](../historico/acervo-inicial.md#snapshots-e-conferência-t02).
