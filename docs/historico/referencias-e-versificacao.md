# Identificação de passagens e correspondência entre edições

> Registro histórico. O [escopo vigente](../escopo.md) orienta o trabalho atual.

## Estado

O leitor T03 consulta capítulos no SQLite pelo contrato `BibleRepository`.
A cobertura é conferida pelo código de livro da fonte, inclusive quando dois
perfis usam o mesmo identificador de catálogo para textos distintos. O caso de
uso aceita correspondências explícitas com evidência, incluindo 1:N e N:1. Os
snapshots BLIVRE e BPM têm versificações próprias e nenhum mapeamento publicado.
A implementação e as verificações estão no [registro da T03](../engenharia/evidencias/leitor-offline-fedora.md).

## Como sabemos o número de um versículo

Em uma Bíblia estruturada, o arquivo já informa livro, capítulo e versículo. O
importador lê esses marcadores; não precisa pedir à IA que descubra cada número.
USFM, por exemplo, usa identificador do livro, `\c` para capítulo e `\v` para versículo.
Exemplo estrutural com texto substituído por marcador:

```text
\id JHN
\c 3
\v 16 [texto desta edição]
```

O adaptador reconhece `JHN` como João, capítulo 3, rótulo de versículo `16`. Valida
estrutura, duplicações e sequência segundo as regras da fonte antes de inserir os dados.
Nomes como João, John e abreviações são aliases de um livro identificado, não novas entidades.
Formatos estruturados também podem registrar numeração alternativa e rótulos publicados.
Fontes: [capítulos e versículos no USFM](https://docs.usfm.bible/usfm/latest/cv/index.html)
e [marcador de versículo](https://docs.usfm.bible/usfm/latest/cv/v.html).

Precisamos distinguir duas identidades:

- **Texto de uma edição:** edição + revisão/snapshot + localização. Identifica o texto
  exato que o usuário está lendo ou que um autor citou.
- **Passagem:** sistema de versificação + livro + capítulo + rótulo/intervalo.
  Permite relacionar materiais à passagem e resolvê-la nas edições compatíveis.

Não usar a frase como chave: traduções podem ter palavras diferentes. Tampouco usar
apenas `livro/capítulo/número` como identificador universal entre todas as tradições.
Preservar rótulos como `3a` ou `3-4` e um ordinal separado para ordenação; não forçar
toda indicação de versículo a um inteiro.

## Relação com materiais e troca de edição

Um registro futuro representará:

```text
material → versão → arquivo → trecho (tempo/página/parágrafo)
                                  ↓ ocorrência de citação
                       passagem em uma versificação identificada
```

Exemplo: o trecho de um podcast entre dois tempos cita João 3:16. A ocorrência guarda
esse alvo e a evidência; quando conhecida, também guarda a edição citada. Ao abrir
João 3:16 no leitor, a consulta inversa recupera esse mesmo trecho. Uma nova citação
mais adiante gera outra ocorrência, preservando o contexto. Não executar IA na navegação.

Ao trocar de edição, verificar cobertura e versificação. Na mesma versificação
verificada, resolver os identificadores diretamente. Entre versificações diferentes,
usar correspondências explícitas, com origem verificável e possibilidade de revisão.
Pode haver relações um-para-muitos, muitos-para-um, conteúdo ausente e ambiguidade.
O USFM prevê [numeração alternativa](https://docs.usfm.bible/usfm/latest/cv/va.html),
justamente porque a numeração pode variar entre edições/tradições.

Sem mapeamento conhecido, informar que a equivalência não foi estabelecida. Não
declarar equivalência só porque os números coincidem. Um perfil de cânon organiza
os livros; ele não acrescenta livros que não existem no arquivo da edição.

## Qualquer Bíblia baixada funcionará?

Não há garantia de importação automática de qualquer arquivo. O formato e a qualidade
da estrutura determinam o trabalho necessário; compatibilidade é declarada por adaptador.

| Entrada | Caminho previsto |
| --- | --- |
| USFM, USX ou OSIS estruturado | Adaptador específico lê marcadores, identifica versificação e valida cobertura. Suporte ainda a implementar. |
| JSON/SQLite de terceiros | Mapear o esquema real da fonte; a extensão sozinha não define campos ou numeração. |
| HTML/EPUB/texto com estrutura consistente | Extrair e validar títulos, números e notas, preservando o original. |
| PDF com texto | Recuperar ordem de leitura e separar cabeçalhos, colunas e notas; pode exigir revisão. |
| Imagem/PDF digitalizado | OCR e revisão; erros não permitem prometer vínculo correto automaticamente. |
| Edição sem um livro/trecho | Mostrar indisponibilidade; usar outra edição instalada quando o usuário escolher. |

Além do formato, precisamos registrar origem, revisão e condições de uso de cada
edição. Adaptadores não podem sobrescrever textos silenciosamente nem esconder lacunas.
## Citações em transcrições são outro problema

Uma transcrição pode conter referência explícita, frase aproximada ou paráfrase. Na
etapa de materiais, a análise produzirá candidatos com evidência e situação de revisão.
Conforme a decisão de 12/11/2026, o piloto usa a transcrição VTT inteira na IA, sem
detectores de citações por regras nem divisão em blocos. O resultado deve ser validado
contra o acervo e sua versificação. Endereço pronunciado e identificação inferida são
distintos; candidatas podem aparecer em Relacionados com essa indicação. Não acrescentar
passagens externas à transcrição nem exigir conferência do áudio. Essa classificação
não altera a fonte da fala ou a numeração original da Bíblia importada.

Ver [contrato de relações](relacoes-e-importacao.md) para entidades, ocorrências,
proveniência, consulta inversa e importação idempotente, e [categorização dos materiais](categorizacao-materiais.md)
para contextos completos, alternativas e feedback pessoal de referências.
