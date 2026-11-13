# Contrato de categorização v1

Formato `tbs.transcript-categorization`, `schema_version: 1`, JSON UTF-8. Escopo:
um material, uma versão e uma faixa. Não é ainda pacote de importação T10.
Objetos não admitem campos extras. Todos os campos abaixo são obrigatórios.
Seletores são `[primeiro_cue, ultimo_cue]`, inteiros inclusivos a partir de 1.
Não guardar tempos redundantes: resolver início/fim nos cues da fonte exata.

O chamador fornece `source` e `processing`; copie-os sem mudar. A fonte identifica
material, revisão da obtenção, arquivo, idioma, origem automática/publicada, hashes
do legível, bruto, mapa de proveniência e manifesto. Paths são relativos à raiz do
material. `media_alignment` permanece `unverified`; não pressupor equivalência.
Direitos de distribuição desconhecidos permanecem `not_verified`, uso local.
O processamento identifica execução, método, modelo quando informado (senão null),
prompt/hash, momento, revisão anterior (senão null) e ausência de conferência de áudio.

A saída tem exatamente:

```json
{
  "format": "tbs.transcript-categorization",
  "schema_version": 1,
  "source": {},
  "processing": {},
  "coverage": {"first_cue": 1, "last_cue": 1935, "complete": true, "source_ending": "complete", "notes": []},
  "contexts": [],
  "marks": [],
  "occurrences": [],
  "themes": [],
  "theme_links": [],
  "people": [],
  "person_material_links": [],
  "issues": []
}
```

O número 1935 acima é apenas exemplo; use a contagem da fonte. `source_ending`:
`complete|interrupted|uncertain`; notes e issues são listas de strings em português.
`complete` declara que toda a transcrição fornecida foi analisada, não que o vídeo
ou discurso estejam completos. Não pode ser true se faltar parte da análise.

## Registros

IDs de contextos/marcações/ocorrências/vínculos usam o namespace `source.material_id`
mais sufixos estáveis (`:ctx:001`, `:mark:001`, `:occ:001`, `:theme-link:001`).
Não renumerar IDs publicados; mudanças futuras usam revisão/linhagem explícita.
Temas/pessoas usam namespace do cadastro de origem. Uma execução inicial pode criar
IDs locais como `tbs:theme:coragem`, `tbs:person:daniel-lopez`, sem afirmar equivalência
com cadastros de outros usuários.

Contexto:
`{"id":"…", "selector":[1,10], "title":"…", "summary":"…", "categories":["explanation"], "resumes_context_id":null}`.
Categorias: `explanation|brief_mention|testimony|related|other` (uma ou mais).
Contextos cobrem todos os cues sem lacunas; podem sobrepor se a continuidade justificar.
Use resumes_context_id somente para retomada após outro raciocínio independente;
nunca criar ciclo nem usar esse campo para remendar cortes de uma explicação
contínua. Relatos, aplicações e citações intermediárias permanecem como marcações
internas enquanto o raciocínio continuar. Não fixar quantidade ou duração de contextos.
Resumo/título são descrições geradas, não falas copiadas.

Marcação:
`{"id":"…", "context_id":"…", "selector":[2,4], "kind":"citation", "title":"…"}`.
Kinds: `citation|testimony|resumption|application`. Deve estar dentro do contexto.
Relatos relevantes são marcados mesmo sem alvos. Uma occurrence tem uma marcação
citation ou resumption. Testimony e application não exigem ocorrência.

Ocorrência:
`{"id":"…", "mark_id":"…", "relation_kind":"explicit", "role":"main", "spoken_reference": "Josué 1:9", "target_mode":"single", "targets":[], "rationale":"…", "review_status":"suggested"}`.
`relation_kind`: `explicit|paraphrase|allusion`; `role`: `main|support|brief`.
Main indica passagem desenvolvida no contexto; support sustenta/complementa esse
desenvolvimento; brief é menção pontual. Pode haver várias principais. Natureza,
papel, certeza do alvo e revisão são eixos distintos.
`spoken_reference` é somente endereço bíblico pronunciado, completo/parcial, ou null.
Nomes de personagens/lugares não são endereços; nomear Josué como pessoa não afirma
uma referência ao livro. Não copiar a citação textual nesse campo.
`target_mode`: `single` (1 alvo), `alternatives` (2+ possibilidades), `components`
(2+ passagens realmente combinadas, com evidência para cada componente). Não usar
components para duas correspondências possíveis da mesma frase. Se outra parte
da fala tiver conteúdo distinto, isso não elimina a ambiguidade da primeira;
separar as ocorrências quando houver evidências distinguíveis. Limitação do formato
deve ser declarada em issues, sem converter dúvida em certeza.
IDs do alvo: ID da ocorrência + `:target:001`.
Revisão é sempre `suggested`. Rationale explica ligação/ambiguidade sem copiar falas.
Referência principal, de apoio e candidata são eixos diferentes. Outra enunciação
em outra posição é outra ocorrência, inclusive em orações e retomadas. Uma
ocorrência ampla não substitui citações internas com alvos/seletores próprios.

Alvo:
`{"id":"…", "scope":"verse_range", "book_id":"JOS", "start":{"chapter":1,"verse":"9"}, "end":{"chapter":1,"verse":"9"}, "address_origin":"spoken", "certainty":"identified", "versification_id":null, "quoted_edition_id":null}`.
`scope`: `book|chapter|verse_range`. Para book, start e end null. Para chapter,
start/end têm chapter inteiro e verse null. Verse é string de rótulo, não inteiro.
O intervalo de versículos precisa ser sustentado pela fala; uma menção geral a
livro/capítulo não deve ser convertida em intervalo de todos os seus versículos.
`book_id` usa códigos USFM de três caracteres (incluindo livros de outros cânones).
`address_origin`: `spoken|inferred`; `certainty`: `identified|candidate`.
Alternativas sempre candidate. Uma inferência inequívoca pode ser identified com
justificativa, mantendo review suggested. Incerteza continua candidate.
Se o livro pronunciado divergir do endereço sugerido, preservar spoken_reference
e registrar a sugestão como candidate/inferred. Descrever a divergência em rationale
e issues. Review suggested não substitui certainty candidate.
Null em versificação significa endereço descritivo ainda NÃO mapeado a uma edição;
T09 deve expor essa pendência, sem vínculo normalizado falso.

Tema: `{"id":"…", "name":"…", "aliases":[]}`.
Vínculo temático:
`{"id":"…", "theme_id":"…", "scope":"context", "entity_id":"…", "evidence_selector":[1,4], "rationale":"…", "review_status":"suggested"}`.
Scope: `material|context|mark`; entity_id aponta para o ID correspondente. Evidência
precisa estar no escopo. Não classificar toda a obra com tema restrito a um relato.
Conferir assuntos próprios dos relatos relevantes; não presumir herança temática
entre contextos nem usar tema para fabricar citação bíblica.

Pessoa: `{"id":"…", "name":"…", "aliases":[], "links":[]}`.
Link de pessoa: `{"kind":"profile", "url":"https://…"}` (lista vazia quando desconhecido).
Professor/material:
`{"id":"…", "person_id":"…", "material_id":"…", "role":"teacher", "basis":"user_metadata", "note":"…"}`.
role `teacher|unknown`; basis `user_metadata|source_metadata`. Não atribui falas.

## Reprocessamento e dados pessoais

Reimportar o mesmo documento conserva IDs; nova análise usa novo processing.id e
previous_revision apontando para a anterior. Fonte modificada exige outra identidade
por hash e realinhamento explícito. Não associar feedback prévio a novos seletores por
coincidência de ordinal. Não incluir feedback pessoal na saída. O modelo e o prompt
são proveniência, nunca certificado de verdade. A aplicação T09 resolverá os seletores
para leitura/player e normalizará associações com as mesmas identidades.
