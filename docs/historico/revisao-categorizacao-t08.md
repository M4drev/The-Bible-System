# Revisão do piloto de categorização — T08

> Registro histórico. O [escopo vigente](../escopo.md) orienta o trabalho atual.

Conferência em 13/11/2026 do arquivo local
`tests/pastor-daniel-arquivos/categorization.t08.json`, fornecido pelo usuário após
execução do Codex em outro terminal com contexto zerado. O arquivo não foi alterado.
SHA-256: `35bd1789bde7aa72c2026fce05dc629d68b342938eef0dbcce43ca3fe62c2a3d`.

**Resultado: estrutura válida, categorização ainda precisa de revisão semântica.**
A T08 permanece aberta; este resultado não libera automaticamente a T09.
Os critérios vêm de [categorização dos materiais](categorizacao-materiais.md),
[contrato de relações](relacoes-e-importacao.md) e
[skill](../../skills/categorize-transcript/SKILL.md).

A análise do arquivo posterior, gerado com a skill atualizada e outro hash, está
na [revisão r2](revisao-categorizacao-t08-r2.md). Os achados abaixo descrevem
exclusivamente a primeira saída.

## O que foi conferido

O validador local passou com 1.935 cues, 14 contextos, 73 marcações,
67 ocorrências e 92 alvos. Há oito temas, dez associações temáticas, quatro
marcações de relatos/testemunhos e uma pessoa associada ao material por metadado
do usuário. Dos alvos, 71 estão `identified` e 21 `candidate`.

Foram conferidos schema, hashes da fonte/bruto/mapa/manifesto/prompt/contrato,
linhagem, IDs, dependências, cobertura dos cues, limites dos seletores e
existência dos endereços no corpus BLIVRE local. Nenhum alvo ficou indisponível
nesse corpus. Todos os 92 alvos têm versificação e edição citada desconhecidas:
isso preserva a incerteza, mas não estabelece equivalência com a BLIVRE.

A revisão resolveu seletores no VTT legível, leu os registros de todas as
67 ocorrências com suas evidências e confrontou os casos acordados e repetições
na fonte. Não houve conferência de áudio ou avaliação da teologia do orador.
A declaração de análise integral no JSON não é, sozinha, prova de que todas as
citações foram registradas. Cobertura por contextos não equivale a completude
semântica das ocorrências.

## Achados que impedem aprovar a categorização

### 1. Ambiguidade em Juízes foi convertida em combinação certa

Em `occ:003` (linha 138 do JSON), cues 44–48, o resultado usa `components` e
marca Juízes 21:25 e 2:12 como `identified`. A fórmula sobre cada um fazer o
que parecia certo também corresponde a Juízes 17:6; essa alternativa foi omitida.

O caso acordado exige preservar 17:6 e 21:25 como alternativas candidatas da
mesma ocorrência. O acréscimo sobre abandonar Deus não resolve essa ambiguidade
nem justifica apresentar o primeiro endereço como identificação única. Se esse
acréscimo receber vínculo próprio, sua evidência e incerteza devem ser avaliadas
separadamente. `review_status: suggested` não substitui `certainty: candidate`.

### 2. A divergência Números/Deuteronômio não ficou candidata

Em `occ:036` (linha 171), cues 910–917, a referência pronunciada “Números” foi
preservada e a justificativa explica a divergência. Porém Deuteronômio 33:5 está
`identified`, enquanto a decisão explícita do piloto exige `candidate` em
Relacionados. A justificativa correta não compensa o estado incorreto do alvo.

### 3. Contextos contínuos foram quebrados por relato e retomada

Os contextos 005/006/007 (linhas 49–51) dividem a explicação sobre Moisés nos
cues 580–763, 764–881 e 882–1089. O corte começa exatamente no relato pessoal.
O relato está marcado corretamente em 764–826, mas fica em outro contexto,
separado da explicação que o motivou. Os vínculos com Êxodo 2/3 e a passagem
sobre Jesurum ficam distribuídos entre contextos distintos.

A narrativa de João 21 é dividida entre os contextos 008/009 (linhas 52–53),
com corte nos cues 1261/1262, entre a aplicação intermediária e a retomada de
Pedro. O próprio título/resumo de 009 declara que ele conclui a narrativa.
Filipenses 3:13–14 fica em 008 e a conclusão de João 21 em 009.

`resumes_context_id` registra uma conexão útil, mas não fornece um intervalo único
com a fala contínua completa. A solução não deve depender de a T09 inferir que
precisa unir esses contextos. Rever a delimitação para manter o raciocínio completo
em um contexto contínuo, conservando relato, citações e retomadas como marcações
internas. Candidatos a revisão são o desenvolvimento de Moisés em 580–1089 e a
narrativa de Pedro iniciada por volta de 1178 até 1317; não são cortes finais aprovados.

Além disso, as passagens desenvolvidas de Êxodo 2/3 e João 21 estão apenas como
`support`. Convém rever seus papéis principais nesses contextos, sem promover
automaticamente toda passagem citada a principal.

### 4. Repetições legítimas ficaram sem ocorrência própria

Há evidências claras na fonte que não aparecem como novas ocorrências:

| Evidência na fonte | Situação no JSON |
| --- | --- |
| Cues 285–287, repetição do cântico de Maria | Lucas 1:46–47 aparece apenas na ocorrência anterior, cues 280–283. |
| Cues 442–443, nova formulação sobre o Cordeiro de Deus | João 1:29 só possui a ocorrência de 430–432. O intervalo amplo de `occ:021` inclui esses cues, mas aponta para Êxodo/Mateus, sem registrar a repetição de João. |
| Cue 1528, nova citação sobre crer e ver a glória de Deus | João 11:40 não possui ocorrência nessa posição. |
| Cue 1720, nova citação sobre crer e ver a glória de Deus | Também não possui ocorrência nessa posição; o JSON volta a registrá-la apenas no cue 1921. |
| Cues 346–347, vida em abundância | João 10:10 aparece em outros momentos, mas não nessa retomada. |

Esses exemplos demonstram perda de repetições; não constituem um inventário
exaustivo de toda omissão possível. Também cabe conferir alusões como a raiz de
amargura em 498–504 e a oração responsiva final, sem criar vínculos só por tema.
Uma correção deve preservar todas as ocorrências sem deduplicar pelo endereço.

### 5. A expulsão do Éden ganhou alcance e certeza excessivos

Em `occ:002` (linha 137), cues 33–36, o alvo é Gênesis 3:1–24 como
`identified`. O caso acordado previa a correspondência candidata da expulsão em
3:23–24. A fala menciona pecado e expulsão, mas não desenvolve individualmente
todos os versículos do capítulo. Um intervalo de versículos abrangente pode fazer
consultas por detalhes não abordados parecerem citações específicas.

Preservar a referência ao livro, distinguir eventual vínculo de capítulo e
identificar a passagem da expulsão como candidata, com endereço inferido.
Não transformar a simples menção ao livro em uma citação de todo o seu capítulo.

## Outros ajustes de qualidade

- `spoken_reference` contém nomes de pessoas/lugares, como “Moisés”, “Egito” e
  “Saul” (`occ:028`, `031`, `033`, `035`, `048`, `049`, `067`). Esse campo foi
  definido como endereço bíblico pronunciado; nesses casos deve ficar nulo se
  nenhum livro/capítulo/versículo foi dito. A evidência permanece no seletor.
- O relato do foragido (`mark:034`, contexto 006) não tem associação temática
  própria, e o contexto 006 tampouco recebe tema. Humildade foi ligada ao contexto
  005 e chamado ao 007. O recorte atual dificulta recuperar esse relato pelos seus
  próprios assuntos sem presumir herança temática entre contextos. Rever os vínculos
  sustentados pela narrativa, além do tema geral atribuído ao material.
- Intervalos longos como `occ:021` (395–456) e `occ:050` (1387–1497) precisam
  separar a evidência de cada alvo e suas retomadas quando isso for necessário
  para o player. O contexto amplo deve preservar a explicação; ele não substitui
  a posição específica das citações internas. A menção aos cinco pães e dois
  peixes em 1271–1274 também merece conferência própria.

## Aspectos bem preservados

A fonte automática legível está identificada por hash, sem cópia da fala em cada
registro; o bruto e o mapa foram preservados. Não foi criado alvo para a brincadeira
com o nome Daniel. O fim interrompido está explícito, sem continuação inventada.
O cadastro do professor não atribui falas por voz, e não há feedback pessoal embutido.
Há alternativas candidatas adequadamente diferenciadas em várias referências
paralelas dos evangelhos e em 1 Coríntios 5:6/Gálatas 5:9. Repetições de Josué 1:9
e Mateus 18:18 foram preservadas em momentos distintos, embora outras tenham faltado.

## Mudança posterior das instruções

Após esta revisão, o usuário solicitou reescrever a skill e dispensou arquivar o
prompt anterior. Prompt e contrato textual atuais têm novos hashes. O resultado
estrutural descrito acima foi obtido antes dessa mudança; a revalidação do mesmo
JSON agora acusa divergência de versão do processamento. O JSON original não foi
alterado. Uma nova categorização deve usar novos metadados, conforme o
[registro de processamento](processamento-transcricoes.md#clareza-das-instruções-após-a-revisão-do-piloto).

## Como repetir a validação

```bash
cd '/home/matheus/Documents/Projects/The Bible System'
python3 tools/transcript-categorization/validate.py \
  tests/pastor-daniel-arquivos/categorization.t08.json \
  --source-root tests/pastor-daniel-arquivos \
  --corpus content/packages/blivre
```

Esta entrega alterou somente documentação. Não foram executados `npm run check`,
`npm run build`, testes Rust/Tauri ou automação do aplicativo nesta revisão, pois
nenhum código foi alterado. A validação estrutural real descrita acima foi executada.
O arquivo original permanece intacto; correções devem produzir outra revisão com
linhagem, preservando os IDs quando a evidência não mudar e registrando mudanças
quando ela mudar. Condições de redistribuição do conteúdo continuam não verificadas.
