# Simplificação de Assuntos — 13/11/2026

> Registro histórico. O [escopo vigente](../escopo.md) orienta o trabalho atual.

O usuário autorizou retirar somente a categorização de Assuntos da skill e da
aplicação e apagar o conteúdo de `tests/pastor-daniel-arquivos`, para fornecer novos
arquivos. As demais propostas discutidas na reflexão não foram implementadas.

## Alterações

A [skill](../../skills/categorize-transcript/SKILL.md) mantém leitura integral,
contextos contínuos, marcações, citações explícitas/indiretas, candidatas,
repetições, professores, proveniência e a auditoria final. A instrução de gerar
Assuntos foi retirada. O [contrato v2](../../skills/categorize-transcript/references/output-v2.md)
e seu [schema](../../skills/categorize-transcript/references/output-v2.schema.json)
removem `themes` e `theme_links`; novas saídas com esses campos são recusadas.
Os arquivos v1 anteriores continuam disponíveis no histórico do Git.

Preparação, validação e geração do artefato de consulta acompanham a versão 2.
Os metadados de uma nova execução devem conter os hashes atuais da skill/contrato.
Não houve nova análise por IA nem reescrita das análises anteriores. A ferramenta
de revisão manual conserva as correções bíblicas por hash e a reconstrução explícita
de proveniência; sua lógica de correção de aliases temáticos foi retirada.
A lista fixa de correções do piloto anterior é histórica e não deve ser aplicada
por coincidência de nome/ordinal a um material novo.

O aplicativo remove filtro, hub, aba, modelos de dados e consultas de Assuntos.
Busca textual em VTT, títulos, resumos e professores continua disponível. A migração
[0005](../../src-tauri/migrations/0005_remove_material_topics.sql) remove tabelas temáticas
e reconstrói o índice de metadados conservando título, professor e resumo, para que
aliases antigos não continuem produzindo resultados. O schema SQLite passa a 5.
A migração preserva Bíblias, materiais, cues, contextos, marcações, ocorrências,
alvos, pessoas, mídias e feedback. As migrações anteriores não foram reescritas.

Categorias de consulta como Explicações, Menções breves, Relatos e Relacionados
permanecem, assim como o tema visual claro/escuro. A remoção diz respeito somente
à classificação temática de conteúdos.

## Limpeza autorizada

Foram removidos 38 arquivos, totalizando 196.475.117 bytes, incluindo mídias,
transcrições, análises e derivados do piloto. A pasta foi mantida vazia, sem
recriar seus arquivos. Ela continua ignorada pelo Git. Nenhum acervo real novo
foi obtido ou gerado.

A limpeza da pasta não apaga os registros de materiais já instalados no SQLite.
As transcrições importadas e avaliações são preservadas; arquivos de mídia que
apontavam para a pasta removida deixam de estar disponíveis. Não houve limpeza
manual do banco pessoal do usuário nessa etapa.

Depois, o usuário autorizou também remover do banco o material
`youtube:3RCNEcRH89o` e seus registros associados. A exclusão foi transacional:
foram retirados a revisão, cues, contextos, marcações, ocorrências, alvos,
professor associado, metadados de mídia, índices e feedback correspondente.
A biblioteca ficou com zero materiais. Integridade e chaves estrangeiras foram
conferidas; contagens das tabelas externas aos materiais e preferências de leitura
permaneceram iguais. Essa limpeza local não faz parte do pacote de código.

## Verificação

- Skill validada com `quick_validate.py` e referências conferidas.
- 21 testes Python de categorização/revisão aprovados, incluindo rejeição dos campos
  removidos e da versão antiga, seletores, repetições e proveniência.
- 13 testes Rust aprovados; formatação, `cargo check` e Clippy sem avisos. O teste
  de migração parte do schema 4 com um alias temático indexado, confirma que ele
  deixa de produzir resultados e preserva referências, texto, professores e aprovação.
- Suítes Node de workspace, endereços de materiais e resolução de passagens aprovadas.
- `npm run check` e builds frontend/Tauri aprovados, incluindo configuração de 380 px.
- As três automações Tauri passaram offline no Fedora: regressão do leitor,
  área de estudo desktop e contexto em 380 px com texto a 200%. A suíte conferiu
  a ausência do filtro/hub/aba de Assuntos e preservou busca textual, professores,
  citações, feedback, áudio/vídeo, seek, comparação, abas, redimensionamento e reabertura.

A [fixture da consulta](../../tests/fixtures/create_material_pilot.py) produz VTT autoral,
125 cues, citações repetidas e um relato, com MP3 de tom contínuo e vídeo AV1/Opus de
cor sólida. Serve aos testes de reprodução, seek e navegação; não é uma pregação
nem certifica correspondência de palavras com áudio. Os arquivos ficam em diretório
temporário e não recompõem a pasta apagada. A [automação da área de estudo](../../tests/workspace-fedora.mjs)
usa essa fixture quando `TBS_MATERIAL_PILOT` não é informado.

Os testes gráficos usam o executável Tauri no Fedora 44, com SQLite temporário e
namespace sem rede externa. Não houve validação Windows, APK ou Galaxy A20.
O aviso de identificador provisório `.app` no build Linux permanece. Nenhum
instalador foi produzido. O usuário autorizou commit e push da entrega acumulada
(T09, área de estudo e simplificação) após conferir a limpeza do banco.

## Abrir e testar

O executável padrão está compilado com a janela normal. Para abrir sem apontar
para o piloto apagado:

```bash
cd '/home/matheus/Documents/Projects/The Bible System'
env -u TBS_MATERIAL_PILOT ./src-tauri/target/debug/the-bible-system
```

Em Materiais, permanecem Buscar conteúdos e Professores. O contexto mantém
Visão geral, Passagens, Transcrição, Marcações e Fonte. Não há filtro ou aba de
Assuntos. Novos arquivos reais dependem do conteúdo que o usuário fornecerá.

Para repetir os testes gráficos com a fixture sintética, após compilar o Tauri:

```bash
GDK_BACKEND=x11 bwrap --unshare-net --bind / / --dev-bind /dev /dev \
  --setenv TBS_OFFLINE 1 node tests/workspace-fedora.mjs
```

A suíte exige ffmpeg com libmp3lame, libaom-av1 e libopus, além do ambiente
WebDriver descrito no [registro da UX](operacao-intuitividade-t09.md).
