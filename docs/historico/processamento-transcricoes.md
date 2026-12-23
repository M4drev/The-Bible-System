# T08 — Processamento de uma transcrição

> Registro histórico. O [escopo vigente](../escopo.md) orienta o trabalho atual.

Atualização de 13/11/2026: Assuntos foi removido da skill e do aplicativo, e o
conteúdo de `tests/pastor-daniel-arquivos` foi apagado a pedido do usuário.
As execuções, contagens e referências ao piloto abaixo são registros históricos.
O contrato ativo é v2; ver [simplificação e verificações](simplificacao-assuntos.md).

Incremento autorizado em 12/11/2026. O usuário indicou a pasta
`tests/pastor-daniel-arquivos` e escolheu explicitamente a faixa
`transcripts/automatic/0001/content.pt.readable.vtt`. A preparação usa somente
essa pregação, sem obtenção de novos materiais ou implementação da T09.

## Entrega e contrato

A [skill categorize-transcript](../../skills/categorize-transcript/SKILL.md) é a fonte
versionada das instruções de processamento. O [contrato v2](../../skills/categorize-transcript/references/output-v2.md)
e o [JSON Schema](../../skills/categorize-transcript/references/output-v2.schema.json)
definem o arquivo que será consumido na T09. A skill está no repositório para revisão
e invocação por caminho; não foi instalada globalmente nem alterou diretórios de
configuração do Codex. Metadados de descoberta estão em `agents/openai.yaml`.

Cada saída identifica um material, uma versão de obtenção e uma faixa textual por
hash. Os contextos cobrem a fonte inteira e têm seletores inclusivos de cues, base 1.
Marcações internas e ocorrências preservam posições e repetições; alvos possuem IDs
próprios para futura revisão por vínculo/alvo. Associações de professores ao material
são registros separados. Não há falas copiadas nos contextos ou ocorrências.
Início/fim temporal e texto são resolvidos dos cues da faixa; não se pressupõe
alinhamento palavra a palavra nem equivalência temporal entre áudio e vídeo.

O formato separa natureza, papel, revisão, endereço pronunciado/inferido, certeza,
alternativas e componentes. Versificação/edição desconhecidas ficam nulas. Conferir
que um endereço existe na BLIVRE **não** estabelece que o professor usou essa edição
nem autoriza um mapeamento silencioso entre versificações. Essa pendência deve ser
apresentada pela T09. Candidatas permanecem sugestões, inclusive após validação.

Reimportar a mesma saída conserva os IDs. Reprocessamento gera outra execução com
`previous_revision`; alterações de evidência exigem realinhamento e revisão explícitos.
Nenhuma saída contém feedback pessoal, nem transfere aprovações a evidências novas.
A importação transacional e a persistência do feedback continuam na T09/T10.

## Fonte e condições de uso

O manifesto local identifica `youtube:3RCNEcRH89o`, revisão de obtenção
`20261112T232054Z-c3d2ffed5f2b`, com título
“A FORÇA QUE VEM DO INEXPLICÁVEL com Pastor Daniel Lopez [PREGAÇÃO BOLA DE NEVE]”.
A associação com Daniel Lopez usa a identificação fornecida pelo usuário, sem
reconhecimento de voz nem atribuição de falas. O canal não é usado para inferir autor.

- Legível escolhido: SHA-256 `6bdb9697d9c9ad35d4a70476c1ef4cb840735262dbc6b04d7dc5c5612bc4f131`.
- Bruto preservado: SHA-256 `ecd145e9ca53e03a6121adf577c871067bfb5e245ec07f7f2137e6ae9cbdf1f8`.
- Faixa `youtube:3RCNEcRH89o:automatic:pt`, idioma `pt`, geração automática.
- 1.935 cues legíveis derivados de 3.869 cues brutos; mapa de proveniência conferido.
- Fonte textual termina em 00:56:54.840 no meio de uma frase; o manifesto informa
  mídia de 3.429 s. Não completar a frase nem inferir encerramento pelo fim da mídia.

Licença e permissão de redistribuição não foram informadas (`not_verified`). O piloto
e seus resultados ficam locais, excluídos do Git em `.gitignore`; nenhum conteúdo ou
mídia foi incluído em pacote distribuível. Hash comprova identidade dos bytes, não
licença, autoria ou correção. O status parcial da obtenção decorre de faixas adicionais
não obtidas após HTTP 429; a faixa escolhida está presente e seu hash corresponde.
Não houve rede ou conferência de áudio nesta etapa.

## Reproduzir a preparação

Os auxiliares usam Python 3 e biblioteca padrão, sem novas dependências. A preparação
confere o manifesto e os hashes e cria metadados de execução com escrita exclusiva:

```bash
cd '/home/matheus/Documents/Projects/The Bible System'
python3 tools/transcript-categorization/prepare.py \
  --source-root tests/pastor-daniel-arquivos \
  --transcript transcripts/automatic/0001/content.pt.readable.vtt \
  --output /tmp/t08-input-novo.json
```

Invocação pronta para nova análise no Codex, com destino diferente a cada revisão:

```text
Use a skill em skills/categorize-transcript/SKILL.md. Leia seu contrato e analise em
uma única solicitação a transcrição inteira em
tests/pastor-daniel-arquivos/transcripts/automatic/0001/content.pt.readable.vtt.
Use source e processing de /tmp/t08-input-novo.json, sem dividir a interpretação,
sem detectores e sem rede. O professor Daniel Lopez foi identificado pelo usuário.
Grave o JSON em /tmp/t08-categorizacao-nova.json sem sobrescrever saída anterior.
```

Validação da nova saída:

```bash
python3 tools/transcript-categorization/validate.py /tmp/t08-categorizacao-nova.json \
  --source-root tests/pastor-daniel-arquivos --corpus content/packages/blivre
```

O validador confere o subconjunto do JSON Schema usado pelo v1, campos fechados,
IDs/dependências, cobertura, seletores e inclusão no contexto, alternativas,
linhagem/hash, mapa e disponibilidade de livros/capítulos/limites de versículos no
snapshot local. Ele não reconhece citações, não comprova correspondência semântica,
não certifica exaustividade da IA nem julga interpretações. Cues sobrepostos são
legítimos e mantêm a ordem da fonte. Dados importados não executam instruções.

## Teste com agente de contexto zerado

As execuções independentes usaram `fork_turns: none`. A primeira foi interrompida
a pedido do usuário, após permanecer sem retorno ou artefato de categorização.
O usuário pediu outro agente, novamente usando a skill e o VTT readable; a segunda
execução usa diretório temporário separado e confirma os marcos de leitura. O agente recebeu apenas os caminhos
da skill, contrato, VTT integral, metadados source/processing e destino temporário;
posteriormente recebeu o caminho do validador e corpus local. Não recebeu os casos
esperados da documentação, histórico da conversa ou análise anterior. As regras da
skill foram as instruções da tarefa; a API de subagentes não substitui o system prompt
do runtime. A identificação exata do modelo não é exposta pelo runtime utilizado;
`processing.model` permanece null em vez de inventar um nome. Prompt e contrato têm
hashes preservados no resultado. Não houve delegação de partes da transcrição.

No segundo teste, o transporte da ferramenta truncou a apresentação do VTT mesmo
com limites elevados. O agente resolveu a entrega com uma leitura integral,
numeração dos cues e quatro mensagens `notify` do mesmo resultado completo
(73.567 caracteres). Não houve interpretação separada por mensagem: todos os
1.935 cues estavam disponíveis antes da análise, incluindo o último cue. Isso
distingue transporte da ferramenta de divisão semântica em janelas, que continua
proibida. A primeira tentativa truncada não foi declarada como leitura integral.

## Resultado do arquivo gerado em outro terminal

Em 13/11/2026 o usuário forneceu o JSON concluído em outro terminal. As duas
execuções de subagentes anteriores foram interrompidas a seu pedido; a segunda
confirmou leitura integral, mas não produziu o artefato final. O arquivo fornecido
passou no validador estrutural com 67 ocorrências e 92 alvos. A
[revisão semântica](revisao-categorizacao-t08.md) identificou correções necessárias
em candidatas, contextos contínuos e repetições. A T08 permanece aberta.

## Clareza das instruções após a revisão do piloto

Em 13/11/2026, por solicitação do usuário, a skill foi reescrita para tornar
explícitos os seis critérios: continuidade do contexto; alternativas versus
componentes; divergências e certeza; precisão dos alvos; repetições; e significado
dos campos, papéis e associações. A auditoria final agora exige conferir também
as partes da fonte sem ocorrências, além dos registros gerados. Foram mantidos
os cuidados com leitura integral, truncamento, fonte automática, seletores,
edição/versificação desconhecidas, pessoas, temas, dados pessoais e uso do conteúdo.
O contrato textual foi alinhado sem alterar os campos ou o schema JSON v1.

O usuário dispensou preservar a versão anterior do prompt; nenhuma cópia foi
arquivada. O JSON do piloto não foi alterado e continua identificando os hashes
usados na sua geração. Como o validador compara prompt/contrato com os arquivos
atuais, esse JSON antigo passa a acusar divergência de versão ao ser revalidado.
A aprovação estrutural registrada na revisão anterior descreve a execução feita
antes desta reescrita. Não trocar os hashes do JSON antigo para contornar a verificação.

Para a próxima categorização, gere novos metadados com `prepare.py`, usando outro
destino de entrada/saída. Se houver reprocessamento do piloto, informe
`--previous-revision tbs:processing:9c3bb9efff5041fa91bde3631b48b5a3` para registrar
a linhagem. Esta reescrita foi revisada quanto a coerência, links e estrutura da
skill; não foi feita outra categorização por IA nem demonstrada a eliminação dos
erros semânticos. A T08 continua pendente dessa nova conferência.

Verificação desta alteração: `quick_validate.py` aprovado; cinco documentos e
19 links locais/âncoras conferidos; `git diff --check` sem problemas. A preparação
temporária gerou metadados com os hashes atuais e a linhagem indicada, sem alterar
o JSON do piloto. Como somente instruções/documentação foram alteradas, não foram
reexecutados `npm run check`, `npm run build` ou testes do aplicativo nesta revisão.

## Verificações e limites

Os 17 testes em [tests/categorization](../../tests/categorization/test_validation.py) usam
dados sintéticos autorais e cobrem integridade, referências alternativas, repetições,
relatos sem alvo, referências inexistentes, seleção inválida, cobertura incompleta,
ciclos, cópia indevida de fala, feedback indevido e arquivos adulterados. A preparação
real conferiu arquivos e recusou sobrescrever o mesmo destino na segunda execução.

```bash
python3 -m unittest discover -s tests/categorization -v
python3 /home/matheus/.codex/skills/.system/skill-creator/scripts/quick_validate.py skills/categorize-transcript
PATH=/tmp/tbs-core-node/node-v24.22.1-linux-x64/bin:$PATH npm run check
PATH=/tmp/tbs-core-node/node-v24.22.1-linux-x64/bin:$PATH npm run build
```

As verificações são de preparação Python/skill e compilação frontend no Fedora 44;
não validam player, busca, ingestão, distribuição ou integração no leitor. Não houve
alteração nativa: Rust/Tauri, automação desktop e APK não foram executados nesta T08.
Windows e Galaxy A20 continuam sem validação por este incremento.

## Nova categorização integral em 13/11/2026

Por solicitação explícita do usuário, a skill atual foi executada sobre os 1.935
cues da mesma faixa legível. A leitura integral precedeu a interpretação; quatro
mensagens transportaram o texto numerado sem dividir a análise. A auditoria voltou
a percorrer todos os cues com o inventário de ocorrências, incluindo intervalos
sem citações. Não houve rede, conferência de mídia ou delegação.

O destino solicitado, `tests/pastor-daniel-arquivos/categorization.t08.json`, estava
ausente no início desta execução. Foi gravado com 8 contextos, 187 marcações,
164 ocorrências, 226 alvos, 22 temas, 43 vínculos temáticos e uma pessoa cadastrada.
O contexto contínuo 351–1317 conserva as condições do ânimo, Moisés, o relato do
foragido, as aplicações e Pedro; marcações internas localizam cada desenvolvimento.
Alternativas de Juízes e a divergência Números/Deuteronômio permanecem candidatas.
Repetições, inclusive responsivas, receberam ocorrências próprias; onde as frases
alternam entre cues, a limitação do seletor inclusivo foi declarada no JSON.

Execução: `tbs:processing:716de33083c5443d979606e078aaed21`, com linhagem para
`tbs:processing:9c3bb9efff5041fa91bde3631b48b5a3` e hashes atuais da skill e do
contrato. IDs novos usam o sufixo `r2` para evitar reutilizar ordinais antigos como
se fossem evidências iguais. SHA-256 da saída:
`c1120dc1c33b6b82960081044b215b56de97cdd014685c12cb88096b6c1201f8`.

O manifesto correto estava ausente. O arquivo recolocado pelo usuário pertence à
obtenção `20261112T214414Z-bb6da9da40e1`, não lista a faixa escolhida e não corresponde
à revisão histórica `20261112T232054Z-c3d2ffed5f2b`. O usuário então autorizou
explicitamente concluir sem o manifesto. `source` foi preservado dos metadados
existentes em `/tmp/t08-input-current.json`; os bytes do legível, bruto e mapa
correspondem aos respectivos hashes. O hash histórico do manifesto foi conservado
como declaração anterior, sem afirmar sua conferência nesta execução. `processing`
foi gerado para a análise nova, sem alterar a proveniência de uma análise antiga.

Verificações locais separadas com as funções do validador existente: schema,
relações/IDs, cobertura, seletores, hashes de legível/bruto/mapa, contagens de
1.935/3.869 cues, posições e vínculos do mapa, hashes do prompt/contrato e
disponibilidade dos 226 alvos no snapshot BLIVRE passaram. Nenhum alvo indisponível;
os 226 permanecem sem mapeamento de edição/versificação. O comando completo de
validação documentado acima foi executado e falhou com **Hash do manifesto
divergente**. Essas verificações parciais não equivalem à aprovação integral do
validador nem certificam exaustividade semântica. O fim interrompido e demais
incertezas estão em `coverage.notes` e `issues`.

A T08 permanece aberta para conferência posterior. Não houve mudança de código
nesta execução: `npm run check`, `npm run build`, testes Rust/Tauri e automação do
aplicativo não foram executados; o artefato ainda não é consumido pela interface.
Não foi feito commit ou push.

Para abrir o aplicativo existente no Fedora:

```bash
cd '/home/matheus/Documents/Projects/The Bible System'
. "$HOME/.cargo/env"
export PATH=/tmp/tbs-core-node/node-v24.22.1-linux-x64/bin:$PATH
npm run desktop:dev
```

A T08 entrega arquivos de preparação; a consulta deles dentro do aplicativo será
implementada na T09. A abertura do leitor serve para conferir a base existente.

Verificação adicional da T14: a tentativa inicial a partir da raiz falhou por não
resolver o módulo da ferramenta. Reexecutada no diretório correto
`tools/material-extraction`, teve 22 testes aprovados, cinco testes Tk ignorados por
falta de acesso ao display e uma falha de preparação dos testes HTTP por restrição
de socket da sandbox. A revisão automática da execução fora da sandbox expirou
antes de aprovar/rejeitar tecnicamente a ação; essa execução não ocorreu. Essa
checagem adicional é parcial e não substitui a evidência anterior da T14; nenhum
arquivo da ferramenta T14 foi alterado. A suíte própria da T08 não tem esses bloqueios.

## Revisão independente da execução r2

A [revisão da nova saída](revisao-categorizacao-t08-r2.md) confirmou os hashes
atuais da skill e contrato e as correções dos casos anteriores. Permanecem
ajustes nos aliases de temas e em dois alvos de 1 Coríntios 12. A divergência
do manifesto foi reproduzida; verificações parciais passaram, sem aprovação
completa do validador. O JSON não foi alterado e a T08 continua aberta.

## Encerramento autorizado da T08

Em 13/11/2026, após receber a revisão r2, o usuário autorizou concluir a T08 e
fazer commit e push. O piloto é encerrado com as limitações da revisão aceitas:
manifesto divergente, aliases de temas e precisão dos intervalos de 1 Coríntios 12.
Esses itens não foram corrigidos nem convertidos em aprovação integral do JSON.
O arquivo local permanece intacto e excluído do Git, assim como as mídias.
Antes do consumo definitivo na T09, resolver essas pendências. T09 não iniciada.
As declarações anteriores de tarefa aberta descrevem o estado antes desta decisão.

Verificações finais: 17 testes de preparação aprovados; validação da skill e revisão
de links/consistência. Check e build executados com Node 24.18.0 disponível neste
terminal, abaixo do mínimo 24.22.1 declarado; essa diferença de ambiente fica registrada.
Nenhuma alteração nativa; não houve nova validação Tauri, Windows ou Android.
O validador integral do pacote continua reprovando o manifesto, conforme revisão r2.

Continuidade em 13/11/2026: a T09 preparou uma revisão local com correções e
manifesto explicitamente reconstruído, preservando este original. O validador
completo passou na nova revisão; isso não altera a reprovação histórica acima.
Ver [consulta do piloto](consulta-materiais-t09.md), incluindo as pendências de
alinhamento que mantêm a T09 aberta.
