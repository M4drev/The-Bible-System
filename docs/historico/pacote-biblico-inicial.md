# Pacote bíblico inicial — contrato v1 da T02

> Registro histórico. O [escopo vigente](../escopo.md) orienta o trabalho atual.

> Registro histórico da entrega T02/T03. Desde a revisão de 11/11/2026, o app usa
> somente BLIVRE; o pacote BPM está arquivado e não é distribuído. Consulte o
> [acervo atual](acervo-inicial.md) e o [plano vigente](../planejamento/plano.md).
> A receita atual prepara apenas BLIVRE; o pacote arquivado não é regenerado por ela.

Versão documental 1, 10/11/2026. Complementa [referências](referencias-e-versificacao.md)
e [relações/importação](relacoes-e-importacao.md). O formato abaixo acompanha os pacotes preparados de
BLIVRE e BPM. A NVA permanece como fonte preservada, sem pacote. A instalação no app
e as verificações SQLite pertencem à T03; este contrato não é um importador geral.

## Fluxo e manifesto

Preparação no PC: fonte imutável → conversão auditável → revisão → JSON/JSONL.
Aplicativo: pacote local conhecido → validação → transação SQLite → leitura por capítulo.
Não interpretar USFM/USFX/HTML no leitor. Originais ficam fora do runtime. Um pacote
por edição/snapshot preserva suas condições de uso. Primeiro contêiner: diretório de
recursos, sem ZIP ou SQL/scripts fornecidos pelo conteúdo. T10 trata entrada arbitrária.

| Campo do manifesto | Regra |
| --- | --- |
| `schema_version` | Inteiro inicialmente 1; rejeitar incompatibilidade antes da escrita. |
| `package_id`, `package_version` | Namespace estável e versão inteira positiva crescente. |
| `edition_id`, `snapshot_id` | Tradução e revisão imutável separadas; não usar só o nome comercial/ano. |
| `title`, `abbreviation`, `language` | Strings não vazias; idioma BCP 47 quando confirmado. |
| `editorial_status` e créditos | Estado declarado pela fonte e aviso local; BPM precisa ser identificada como rascunho. |
| `source` | URL do arquivo, bytes e SHA-256 do original. Snapshot identificado pelo hash, créditos e metadados de origem preservados. |
| `rights` | Identificador/declaração de uso; `credits.txt` e `source-notice.txt` preservam atribuição, fonte, licença/aviso e transformações. |
| `preparation` | Caminho e versão da receita. Resultado da revisão em [acervo](acervo-inicial.md). |
| `versification_id` | Sistema auditado; sem prova de sistema compartilhado, namespace próprio do snapshot, sem equivalência externa implícita. |
| `files`, `records` | Lista dos arquivos com caminho, bytes e SHA-256; totais por tipo de registro. Manifesto não inclui seu próprio hash. |
| `coverage` | Inventário de livros/capítulos/unidades de verso e lacunas; label composto conta como uma unidade. |
| `mappings` | Vazio nestes dois pacotes. Nenhuma equivalência externa foi publicada. |

Hashes verificam integridade relativa ao manifesto, não autoria. A T03 deve vincular
os recursos esperados ao build/distribuição; um manifesto arbitrário não vira confiável
só por conter hashes. O [registro da T03](../engenharia/evidencias/leitor-offline-fedora.md) descreve o build e os testes.
Preferências ficam separadas logicamente do acervo substituível;
biblioteca no diretório de dados da aplicação, sem escrever ao lado do executável.

## Registros UTF-8

`records.jsonl` traz um registro por linha, discriminado por `type`:

| Tipo | Campos e invariantes |
| --- | --- |
| `book` | `code`, `title`, `abbreviation`, `ordinal`; código original e ordem da edição. |
| `chapter` | `book_code`, `number`, `source_label`, `ordinal`; número inteiro validado, label preservado. |
| `verse` | `book_code`, `chapter`, `label`, `ordinal`, `source_locator`, `text`, `style`, `paragraph_start`; label string e ordinal único no capítulo. `text: null` indica marcador publicado apenas com nota. |
| `block` | `book_code`, `chapter` opcional, `before_verse_ordinal`, `style`, `text`; introduções/títulos e texto editorial fora de um verso. |
| `note` | `book_code`, `chapter` opcional, `verse_ordinal` opcional, `kind`, `caller`, `text`; nota preservada separadamente. |

Identidade do texto combina edição/snapshot e código de livro/capítulo/ordinal; o
localizador `bcv` e o rótulo original são preservados. Versos que atravessam parágrafos
carregam quebras `\n`; espaços de diagramação do XML são normalizados. Estilos inline
são achatados no texto derivado; os originais USFX preservam a marcação. Notas e títulos
não entram no índice bíblico. Renderizar como texto, sem executar conteúdo de origem.

`canon-profiles.json` lista perfil/título e, em ordem, `{book_id, source_code}`. O
`source_code` sem registro correspondente significa livro indisponível naquela edição.
`credits.txt` contém os créditos legíveis; `source-notice.txt` mantém a declaração de
origem como dado, sem renderizar HTML. Um manifesto futuro com mapeamentos deve declarar
sistemas origem/destino, referências/intervalos, revisão/estado e evidência.

Catálogo de edição não tem limite fixo de 66/73 entradas: perfis organizam os livros.
BLIVRE/NVA continuam sem livros adicionais ao mudar cânon. BPM exige conferir Ester e
Daniel gregos, Carta de Jeremias/Baruc, Susana, Bel e o Dragão e oração/cântico de Daniel.
Não concatenar variantes integrais como se fossem apenas acréscimos. Preservar os
localizadores originais ao agrupar conteúdo por perfil. Mapeamentos admitem 1:1, 1:N,
N:1, lacuna/ambiguidade; números iguais e transitividade não provam equivalência.

## Instalação e fixtures

Validar versão, UTF-8 estrito, arquivos/bytes/hashes e caminhos confinados, sem symlinks,
`..`, caminhos absolutos ou arquivos extras. Proposta de limites a confirmar com dados:
128 MiB por pacote, 1 MiB por linha, 100 mil unidades de verso e mil entradas de livro.
Ler JSONL incrementalmente; não carregar o corpus inteiro na UI ou no instalador.

Na transação, validar tipos, unicidade, FKs, ordem, rótulos/contagens e referências;
ativar chaves estrangeiras por conexão. Construir/conferir índice derivado antes de
commit. Catálogo, textos, pacote e índices ficam disponíveis juntos. Falha/cancelamento
faz rollback e preserva a biblioteca anterior. Mesmo ID/versão/hash é idempotente;
mesmo ID/versão com bytes diferentes é conflito. Nova versão é validada antes de
substituir dados; não apagar snapshots referenciados sem política explícita.

| Fixture proposta | Resultado a verificar |
| --- | --- |
| Snapshots/perfis/livro faltante | Identidade preservada; cânon não acrescenta conteúdo; ausência diferente de falha. |
| Labels compostos e saltos | Ordem pelo ordinal; nenhuma fabricação de versos para preencher lacunas. |
| Notas/poesia/Unicode/RTL | Corpo e notas separados; verso atravessa parágrafos e preserva Unicode. |
| Mapeamento 1:N/N:1/desconhecido | Todos os alvos/evidências conservados, sem equivalência automática. |
| Hash/UTF-8/FK/IDs inválidos | Rejeição útil sem danificar a biblioteca anterior. |
| Reimportação/conflito/interrupção | Idempotência, conflito explícito e rollback incluindo FTS. |
| Busca textual | Caixa/acentos, termos literais, paginação, nota excluída e corpus original intacto. |

Dados sintéticos terão namespace `fixture:` e texto explicitamente artificial, sem
atribuição a uma tradução. Amostras reais precisam de fonte e condições de uso.
Fixtures de conversão em [tests/preparation](../../tests/preparation) e receita em
[tools/prepare_initial_bibles.py](../../tools/prepare_initial_bibles.py). Os testes de
instalação, mapeamento, FTS e retomada são da T03. Consultar o [registro dos snapshots](acervo-inicial.md).

```sh
python3 -B -m unittest discover -s tests/preparation
python3 -B tools/prepare_initial_bibles.py
```

A geração requer apenas os dois ZIP USFX fixados e Python local. Não consulta rede.
Conferir contagens/hashes do manifesto após gerar. O pacote da NVA não é gerado.
