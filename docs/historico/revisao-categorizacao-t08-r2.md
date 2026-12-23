# Revisão da nova categorização — T08, execução r2

> Registro histórico. O [escopo vigente](../escopo.md) orienta o trabalho atual.

Revisão em 13/11/2026 do JSON fornecido pelo usuário após o uso da skill atualizada:
`tests/pastor-daniel-arquivos/categorization.t08.json`.
SHA-256: `c1120dc1c33b6b82960081044b215b56de97cdd014685c12cb88096b6c1201f8`.
Execução: `tbs:processing:716de33083c5443d979606e078aaed21`.
O arquivo foi apenas lido; não houve correção de dados ou mudança da skill.

**Resultado: principais falhas anteriores corrigidas; faltam ajustes pontuais
na categorização e a resolução da proveniência do manifesto para validação completa.**
A [primeira revisão](revisao-categorizacao-t08.md) corresponde ao JSON anterior,
com outro hash. O [registro de processamento](processamento-transcricoes.md)
documenta a geração e a autorização dada no outro terminal para terminar sem
ter o manifesto correto disponível. Esta revisão mantém essa limitação explícita.

O campo `basis` das [correções do piloto](../../tools/transcript-categorization/pilot-corrections.json) preserva o caminho original deste registro, `docs/revisao-categorizacao-t08-r2.md`.

## Verificações executadas

O arquivo tem 8 contextos, 187 marcações, 164 ocorrências, 226 alvos, 22 temas,
43 associações temáticas e uma pessoa associada por metadado do usuário.
Dos alvos, 100 estão `identified` e 126 `candidate`; todos continuam `suggested`
no eixo de revisão, sem aprovação pessoal/global.

| Verificação | Resultado |
| --- | --- |
| Schema fechado, IDs e dependências | Passou. |
| Cobertura, seletores e inclusão no contexto | Passou: 1.935 cues. |
| Hashes do VTT legível, bruto e mapa | Conferem. |
| Hashes da skill e do contrato atuais | Conferem com `processing`. |
| Contagens e seletores do mapa legível → bruto | Conferem: 1.935 / 3.869 cues. |
| Endereços dos 226 alvos no corpus BLIVRE local | Disponíveis; isso não certifica o vínculo semântico. |
| Edição citada e versificação | Desconhecidas nos 226 alvos, sem mapeamento presumido. |
| Validador completo | Falhou: `Hash do manifesto divergente`. |

As verificações independentes acima usaram as funções do validador existente e
conferência explícita dos hashes/mapa, sem alterar seus critérios nem o JSON para
forçar aprovação. Não equivalem a um resultado completo `valid: true`.

A revisão leu os registros das 164 ocorrências, suas justificativas e evidências
resolvidas por seletores, confrontou os casos anteriores e conferiu no texto bíblico
local os intervalos de 1 Coríntios 12 discutidos abaixo. Não houve conferência de
áudio/vídeo, pesquisa externa ou avaliação da teologia. A revisão não certifica
que a categorização seja exaustiva.

## Correções verificadas em relação ao primeiro resultado

- **Gênesis:** `r2-004` preserva a referência ao livro; `r2-005` registra a expulsão
  em Gênesis 3:23–24 como candidata. Não há o antigo intervalo certo de 3:1–24.
- **Juízes:** `r2-008` usa alternativas candidatas para 17:6 e 21:25. A unidade
  sobre abandono de Deus tem ocorrência própria, `r2-009`, também candidata.
- **Jesurum:** `r2-080` preserva “livro de Números” e apresenta Deuteronômio 33:5
  como `candidate/inferred`, explicando a divergência.
- **Contextos:** o intervalo contínuo 351–1317 preserva Moisés, o relato do foragido,
  as aplicações e a sequência de Pedro. As partes são marcações internas, sem os
  antigos cortes que exigiam reconstruir a explicação com `resumes_context_id`.
  A extensão do intervalo, por si só, não é defeito: não há limite arbitrário de duração.
- **Papéis:** passagens desenvolvidas de Êxodo e João 21 agora estão como `main`;
  apoios como Lucas 5 e Filipenses 3 conservam seu papel e suas posições.
- **Repetições apontadas:** há ocorrências próprias para Lucas 1:47 em 285–287,
  João 1:29 em 442–443, João 10:10 em 345–347 e João 11:40 em 1528–1529 e 1720.
  A reformulação de 1707–1708 permanece candidata. Citações internas, como os
  cinco pães e dois peixes, também receberam registros próprios.
- **Campos e relatos:** `spoken_reference` não contém mais os nomes narrativos
  Moisés, Egito ou Saul como se fossem endereços. O relato do foragido recebeu
  associações a assuntos próprios; os relatos de cura foram marcados separadamente.
- **Outros cuidados:** não há alvo para a brincadeira com Daniel; o fim interrompido,
  a origem automática e a ausência de conferência de mídia permanecem explícitos.

## Pendências encontradas

### 1. O manifesto presente pertence a outra obtenção

O JSON declara revisão `20261112T232054Z-c3d2ffed5f2b` e manifesto com hash
`deaeb91ca2a14e5fc933912bd617dd6942f3b85f3988966cc8219d3993f6cf5e`.
O `manifest.json` disponível pertence a `20261112T214414Z-bb6da9da40e1`, tem hash
`936a56aa008b8c944b4d104bc8d2d3e5e2ba57b3110571e1ca1fc4b54cae4225` e não lista
a faixa escolhida. Essa diferença não foi ocultada: está nos `issues` e no registro
da execução. A autorização para terminar sem o manifesto não torna a validação
completa aprovada.

Para resolver a proveniência, é preciso recuperar o manifesto correspondente ou
registrar explicitamente uma reconstrução verificável dessa obtenção. Não trocar
apenas o hash ou a revisão no JSON para coincidir com o arquivo incorreto e não
apresentar um manifesto reconstruído como se fosse o original.

### 2. Opostos foram cadastrados como aliases de temas

No cadastro de temas, linhas 7844–7864:

| Tema | Aliases problemáticos |
| --- | --- |
| Humildade | Autossuficiência; Orgulho |
| Fé | Incredulidade |
| Perdão | Amargura |

Esses termos podem participar do mesmo raciocínio, mas não são nomes alternativos
do mesmo assunto. A confusão passa a afetar buscas e hubs: buscar incredulidade
poderia resolver diretamente o ID de fé como se as identidades fossem equivalentes.
O [contrato de relações](relacoes-e-importacao.md) distingue nomes alternativos
de assuntos relacionados.

Usar temas distintos com associações sustentadas nos trechos pertinentes ou
remover os aliases indevidos. A evidência pode associar um trecho aos dois temas;
isso não exige fundir suas identidades. Esta observação não classifica a teologia.

### 3. Dois intervalos de 1 Coríntios 12 excedem a evidência local

Em `occ:r2-055` (linha 3883), o seletor 557–560 contém operação de maravilha e
interpretação de língua, intercaladas com qualidades do fruto do Espírito.
O alvo é 1 Coríntios 12:8–10 e a justificativa menciona sabedoria/conhecimento,
mas essas palavras só aparecem nos cues 563–564. Para o seletor 557–560, o alvo
sustentado pela enumeração é o versículo 10; os versículos 8–9 não estão ali.

Em `occ:r2-159` (linha 3912), cues 563–566, aparecem sabedoria/conhecimento e
maravilhas/línguas/interpretação. Isso sustenta 12:8 e 12:10, mas o intervalo
12:8–10 também inclui o versículo 9, que trata de fé e dons de curas. Esses dons
não aparecem nesse seletor. Não confundir as palavras genéricas “Espírito” e “dom”
com evidência para todos os itens da lista bíblica.

Rever os alvos com a mesma precisão dos seletores: restringir `r2-055` ao conteúdo
sustentado e representar 8 e 10 em `r2-159` sem inserir 9 por continuidade numérica,
por exemplo com alvos componentes distintos. O validador confere a existência dos
endereços, mas não detecta esse excesso de abrangência semântica.

## Limitação declarada da oração responsiva

As ocorrências `r2-147`/`162`, `148`/`149` e `150`/`151` usam seletores contínuos
sobrepostos para frases repetidas de forma intercalada. O JSON declara a limitação
do contrato, que não admite seletores descontínuos, e não atribui as falas a pessoas.
A sobreposição, por si só, é permitida. Esses intervalos devem ser lidos como
posições no bloco responsivo; não certificam uma fala isolada de um participante.

## Estado e reprodução

A T08 permanece aberta pelos ajustes indicados e pela proveniência pendente do
manifesto. O JSON original continua intacto. Nenhuma nova categorização foi feita.
Somente documentação foi alterada nesta revisão; `npm run check`, `npm run build`,
Rust/Tauri e automação do aplicativo não foram executados, pois não houve alteração
de código. Foram executadas as verificações reais listadas acima e revisão de links.

O comando completo continua reproduzindo a falha de manifesto:

```bash
cd '/home/matheus/Documents/Projects/The Bible System'
python3 tools/transcript-categorization/validate.py \
  tests/pastor-daniel-arquivos/categorization.t08.json \
  --source-root tests/pastor-daniel-arquivos \
  --corpus content/packages/blivre
```
