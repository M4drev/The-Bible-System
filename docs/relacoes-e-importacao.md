# Relações explícitas e importação futura

Contrato arquitetural de 10/11/2026, refinado em 12/11/2026 pelas decisões de
[categorização e consulta dos materiais](categorizacao-materiais.md). Nenhum
importador ou pipeline de IA está sendo implementado neste refinamento documental.
O objetivo é preservar as identidades e fronteiras necessárias. A preparação local
da T08 e seu contrato operacional estão em
[processamento de transcrições](processamento-transcricoes.md); o JSON ilustrativo
abaixo continua sendo apenas exemplo conceitual.

## Padrão comum de relações

**Professores/pessoas, materiais, arquivos, trechos, passagens e temas/princípios
têm IDs estáveis e relações explícitas.** SQLite guarda entidades e associações;
JSON/JSONL transporta esses mesmos registros por ID. Leitor, player, hubs e grafo
consultam uma única base, sem manter cópias próprias dos vínculos.

Cada relação possui origem, destino, tipo e proveniência; posição/evidência e estado
de revisão são registrados quando aplicáveis. Usar tabelas de associação tipadas,
com referências válidas, em vez de nomes soltos ou pares de IDs sem regra de integridade.
Uma relação pode ser consultada nos dois sentidos sem inverter seu significado nem
precisar de outro registro: “trecho cita passagem” também responde “quais trechos citam esta passagem?”.

| Relação registrada | Consulta a partir da origem | Consulta a partir do destino |
| --- | --- | --- |
| Professor associado ao material | Materiais desse professor | Professores cadastrados para esse material |
| Material contém arquivo/trecho | Arquivos e trechos da obra | Material ao qual pertencem |
| Contexto contém marcação/trecho | Partes e retomadas do raciocínio completo | Contextos dos quais a parte participa, sem copiar a fala |
| Trecho cita passagem, por uma ocorrência | Passagens citadas no trecho | Trechos e materiais que citam a passagem |
| Contexto desenvolve passagem ou a usa como apoio | Passagens principais e de apoio, com evidência | Contextos completos e suas marcações pertinentes |
| Material associado a tema/princípio | Assuntos do material | Materiais desse assunto |
| Trecho associado a tema/princípio | Assuntos abordados nessa parte | Partes relevantes e respectivos materiais |
| Passagem associada explicitamente a tema/princípio | Assuntos associados à passagem | Passagens relacionadas ao assunto |

Os vínculos temáticos com passagens exigem registro próprio. Um podcast associado
a “esperança” e contendo uma citação não torna automaticamente essa passagem uma
referência sobre esperança. Navegação por vários vínculos mostra o caminho encontrado,
sem transformar a conexão indireta em uma afirmação nova.

As funcionalidades de materiais, hubs e player são futuras; a base de leitura
bíblica já foi entregue na T03. A próxima etapa segue a autorização e o
[plano](plano-implementacao.md), sem implementação automática por este contrato.

## 1. O que uma relação afirma

**“O trecho X, da versão V do arquivo Y, pertencente ao material M, cita a passagem Z.”**

```text
Material → versão → arquivo → trecho/localizador → ocorrência → alvo(s) bíblico(s)
                                                 ↑                ↓
                                           material aberto ← passagem aberta
```

| Registro | Informação necessária |
| --- | --- |
| Pessoa/professor | ID estável, nome de exibição, nomes alternativos e links identificados por tipo; não usar o nome como chave. |
| Professor/material | IDs da pessoa e do material, origem do cadastro e papel apenas se conhecido nos metadados. Não identificar participantes pelo áudio/vídeo nesta fase. |
| Material | ID estável, título, tipo (podcast, pregação, artigo etc.), idioma, origem e associações aos professores; receber de outro usuário não muda a autoria. |
| Versão do material | Revisão identificável; uma edição/regravação não sobrescreve as posições da anterior. |
| Arquivo | ID, versão de origem, tipo, idioma, hash e caminho local; admite texto, áudio e vídeo. |
| Contexto de aprendizagem | ID e intervalo contínuo da fonte que preserva o raciocínio; vínculos principais e de apoio, sem limite arbitrário de duração. |
| Trecho/marcação | ID, arquivo e localizador; referencia a transcrição versionada. Marcações internas identificam citações, relatos/testemunhos e retomadas sem retirar falas do contexto. |
| Ocorrência | ID, trecho, contexto quando aplicável, natureza da relação, responsável/processamento de origem e situação de revisão do vínculo. |
| Alvo bíblico | Escopo, livro, capítulo/versículos quando aplicáveis e sistema de versificação; edição citada apenas quando identificada. |
| Feedback pessoal | Usuário local, vínculo/alvo e versão, decisão e momento; separado da fonte e da revisão do pacote. |
| Tema/princípio | ID estável, nome, descrição opcional e nomes alternativos para pesquisa; por exemplo esperança ou momentos difíceis. |
| Associação temática | Tema e alvo explícito (material, trecho ou passagem), com origem do preenchimento e evidência quando disponível. |

Um trecho pode ter várias ocorrências e cada ocorrência pode apontar para vários
alvos, por exemplo uma fala que combina duas passagens. Alvos efetivamente combinados
e alternativas incertas são situações diferentes. Referência explícita/inferida,
paráfrase e alusão descrevem a ligação com a fala; associações temáticas têm registros
próprios. O papel no contexto (principal ou apoio), as categorias de consulta e a
situação de revisão são informações distintas, sem classificar a teologia do autor.

No piloto de pregações, o VTT versionado é a única fonte textual da fala para análise,
leitura e acompanhamento da reprodução. Contextos, ocorrências e marcações guardam
seletores dessa fonte; não guardam uma cópia da transcrição a cada vínculo. O texto
do intervalo é resolvido para apresentação. Índices de pesquisa são reconstruíveis.
Relatos pessoais e referências internas permanecem na sequência contínua e podem
ser encontrados pelo contexto, sem transformar um caminho indireto em citação direta.

Localizadores previstos:

- Áudio/vídeo: tempo inicial e final em milissegundos; fim desconhecido permanece nulo.
- Texto/artigo/EPUB: bloco ou capítulo estável e intervalo textual, com trecho exato
  para conferência. Definir unidade dos offsets no formato; nunca misturar bytes,
  unidades UTF-16 e caracteres silenciosamente.
- PDF: página física e posição/trecho quando disponível; número impresso é metadado
  separado. OCR, se houver, precisa de versão e correspondência com a página.
- Material inteiro: localizador explícito `whole`, quando o vínculo realmente se aplica
  à obra inteira; não inventar timestamps para simular precisão.

## 2. Exemplo para preenchimento futuro pelo Codex

JSON de intercâmbio ilustrativo e reduzido, não esquema final nem vínculo já verificado.
IDs com prefixo `exemplo:` são fictícios. A passagem é a candidata discutida no
[exemplo do podcast](pesquisas/pesquisa-arquitetura.md#4-citações-sem-referência-direta).

```json
{
  "schema_version": 1,
  "occurrence_id": "exemplo:citacao-001",
  "material_id": "exemplo:podcast-001",
  "material_version_id": "exemplo:podcast-001-v1",
  "context_id": "exemplo:contexto-001",
  "excerpt": {
    "id": "exemplo:trecho-001",
    "asset_id": "exemplo:audio-001",
    "selector": {
      "kind": "time_range",
      "start_ms": 8719000,
      "end_ms": null
    },
    "transcript_version_id": "exemplo:transcricao-pt-v1",
    "transcript_selector": {
      "kind": "cue_range",
      "start_cue_id": "exemplo:segmento-001",
      "end_cue_id": null
    }
  },
  "relation_kind": "paraphrase",
  "targets": [
    {
      "scope": "verse",
      "book_id": "REV",
      "chapter": 3,
      "verse_start": 10,
      "verse_end": 10,
      "versification_id": "exemplo:versificacao-001",
      "quoted_edition_id": null
    }
  ],
  "provenance": {
    "method": "codex",
    "processing_run_id": "exemplo:analise-001"
  },
  "link_status": "suggested"
}
```

O contexto e os segmentos deste exemplo são fictícios, não localizadores conferidos
do podcast. Fim desconhecido continua nulo. A fala é resolvida da faixa referenciada,
não de um campo de texto copiado dentro da ocorrência.

No SQLite, normalizar material, arquivos, contextos, trechos, ocorrências e alvos em
tabelas, ligando-os por chaves. O JSON transporta esses registros e as dependências.
Os pacotes incluem também pessoas, associações professor/material, temas e vínculos
temáticos referenciados pelos IDs; não repetem o cadastro completo em cada ocorrência.
Para alvo de capítulo/livro, usar `scope` correspondente e omitir campos de versículo
ou capítulo que não se aplicam. Intervalos podem abranger mais de um capítulo.

## 3. Abrir a Bíblia e encontrar os materiais

O leitor terá acesso a **Materiais relacionados** na própria passagem. A consulta
é local e usa os vínculos salvos, independentemente de quem os criou.

| Leitura aberta | O que recuperar |
| --- | --- |
| Versículo/intervalo | Citações cujo alvo intersecta a passagem; materiais de contexto explicitamente ligados ao capítulo/livro. |
| Capítulo | Citações de seus versículos, intervalos que o atravessam e vínculos do capítulo; contexto do livro. |
| Livro | Vínculos do livro, capítulos e versículos contidos nele. |

A lista abre em Todos, agrupada por material, com explicações/aplicações antes das
menções breves. Dentro desses grupos, priorizar a pertinência à passagem e indicar
a abrangência: “neste versículo”, “neste capítulo” ou “sobre este livro”. Uma citação
de Apocalipse 3:11 não aparece como citação direta de 3:10 só por compartilhar o capítulo.

Cada resultado deve permitir identificar material/autor, trecho, tempo/página e
passagem citada. Ao selecionar, oferecer o contexto contínuo completo e navegação
pelas marcações internas. Agrupar os contextos compartilhados sem perder ocorrências.
Outras referências ficam em uma área expansível. Os filtros e papéis seguem a
[categorização](categorizacao-materiais.md#6-categorias-para-consulta); Leituras bíblicas
não é um filtro próprio. Ausência de vínculos resulta em estado vazio.

Relacionados admite referências de apoio e candidatas sustentadas pela transcrição,
com indicação da diferença. Alternativas podem ser encontradas nas passagens
candidatas sem afirmar que foram todas citadas. Não acrescentar sugestões externas
da IA. Preservar o endereço pronunciado separadamente do inferido, sem reescrever a fala.

A consulta inversa usa o mesmo registro: não gravar duas cópias da relação. Índices
por livro/intervalo e por material/trecho evitam varrer todos os arquivos durante a leitura.
Relações de capítulo/livro são recuperadas por abrangência; não gerar milhares de
relações artificiais para todos os versículos descendentes.

Mapear versificações explicitamente ao trocar edição. Se não houver equivalência
conhecida, manter a referência original acessível sem afirmar que o vínculo foi mapeado.
A escolha de cânon organiza os livros; não muda o conteúdo nem a identidade de uma edição.

## 4. Repetições, revisão e intercâmbio

- Outra menção ao mesmo versículo, em outro tempo/página, é outra ocorrência legítima.
- Reimportar o mesmo pacote mantém IDs e não duplica ocorrências.
- IDs precisam de namespace estável de origem para pacotes de usuários diferentes.
- Hash igual permite reutilizar bytes de um arquivo; não prova que duas ocorrências
  ou duas obras sejam semanticamente iguais.
- Novo processamento preserva revisões manuais. Novas transcrições podem deslocar
  posições textuais; manter linhagem e realinhar, sem sobrescrever localizadores antigos.
- Traduções de legenda se ligam à mesma ocorrência original, sem multiplicar citações.
- Revisão do vínculo significa conferir passagem/localizador, não julgar a interpretação.
- Feedback do usuário é pessoal e por vínculo/alvo/versão: aprovar, indicar que não
  corresponde e desfazer/rever. Não modifica o VTT, não aprova outros alvos e não
  transforma uma avaliação pessoal em revisão global do pacote.
- Reimportar/reprocessar preserva o feedback pessoal e sua linhagem; evidência
  modificada não herda aprovação silenciosamente. A consulta e o feedback funcionam
  offline e não exigem conta. A conferência de áudio não é requisito da preparação.

## 5. Fronteira de importação futura

Arquitetura prevista: **receber → detectar formato → validar → normalizar → conferir
referências → importar em transação → atualizar índices**. Importar arquivos soltos
e importar pacotes compartilhados são entradas diferentes para essa mesma fronteira.

O leitor depende dos dados normalizados, não do formato de origem. Cada formato
terá um adaptador com versão e capacidades declaradas. Formatos suportados serão
adicionados incrementalmente; “arquivos em geral” não promete interpretar todo formato.

Validações a implementar junto ao importador:

- Extensão, MIME, assinatura e resultado do parser compatíveis; limites de tamanho,
  quantidade de arquivos e espaço disponível, sem carregar arquivos grandes inteiros na RAM.
- Manifesto/schema versionado, campos obrigatórios, idiomas, hashes e dependências.
- IDs/referências existentes, intervalos válidos e posições dentro do conteúdo quando
  verificável. Dado ausente fica pendente; não corrigir por suposição silenciosa.
- Referências a professores e temas presentes no pacote ou já resolvidas na biblioteca.
  Não fundir pessoas por nome igual, nem temas apenas por semelhança de rótulo; preservar
  namespaces de origem e registrar equivalências explicitamente quando confirmadas.
- Pacotes compactados sem caminhos que escapem do destino, arquivos executáveis ou
  expansão desproporcional. Conteúdo importado não executa scripts/instruções.
- Estado temporário isolado e confirmação atômica; falha preserva a biblioteca anterior.
  Reimportação, versões incompatíveis e conflitos devem produzir resultado compreensível.

Vídeos locais são tipos de arquivo previstos. Conversão para áudio, codecs suportados
e reprodução serão detalhados nessa etapa; não descartar o vídeo original silenciosamente.
A preparação de fontes online oferece áudio/legendas como opção econômica e vídeo
completo quando escolhido pelo usuário, informando o maior espaço ocupado antes
da obtenção. Arquivos de vídeo também podem ser importados de outros usuários.
Compartilhar arquivos não exige servidor, conta ou sincronização remota na arquitetura.

## 6. Legendas

No piloto, a faixa VTT versionada também fornece o texto para leitura dos contextos
e análise integral por IA. Resolver os seletores para leitura e reprodução a partir
da mesma fonte; não produzir um TXT obrigatório nem cópias de fala por resultado.

Persistir ID da faixa, idioma, origem, tipo de geração e, em traduções, a faixa de
origem quando conhecida. A seleção separa **Publicadas** e **Automáticas**; estas
identificam transcrição automática e tradução automática. Uma tradução automática
de uma faixa publicada continua sendo automática, preservando a proveniência da faixa-base.
Faixas de origem desconhecida são indicadas como tal. Não presumir revisão humana
apenas porque o canal publicou uma faixa.

## 7. Hubs de professores e temas/princípios

**Professor:** perfil com nome, links e materiais associados disponíveis no app.
Um material pode pertencer ao hub de mais de um professor sem duplicar a obra ou os
arquivos. O acervo inicial terá podcasts/vídeos com uma ou duas pessoas, associadas
pelo cadastro ou fonte conhecida. Uma pessoa apenas mencionada na conversa não vira
autora/participante cadastrada do material. Canal publicador e professor não são
automaticamente a mesma entidade.

**Limite desta fase:** não identificar participantes, separar vozes ou atribuir
trechos a falantes, nem mesmo quando houver duas pessoas. Os vínculos bíblicos e
temáticos são do trecho/material. Atribuição de fala poderá ser acrescentada depois
por outras ferramentas de IA, sem mudar IDs de materiais, trechos e ocorrências.
A associação professor/material já admite vários registros; não fixar limite de duas
pessoas no esquema para representar o recorte temporário do acervo.

**Tema/princípio:** hub com materiais, trechos e passagens explicitamente associados,
pesquisa por palavras e filtros combináveis por assunto, professor e tipo de material.
Uma busca por “esperança” pode usar nomes/aliases de temas e texto indexado de títulos,
descrições e transcrições. Distinguir o resultado por classificação temática daquele
encontrado por palavra no texto, exibindo o trecho ou motivo correspondente.

Classificar assuntos/princípios é descritivo; não envolve julgar a teologia dos
professores. Uma associação restrita a um trecho permite encontrar o material no
hub, mas não classifica automaticamente todos os seus trechos. Não ter tema atribuído
significa “ainda não classificado”, não “certamente não aborda esse assunto”.
Nomes alternativos facilitam a busca; assuntos relacionados, como esperança e
momentos difíceis, mantêm identidades distintas em vez de serem fundidos como sinônimos.

Regras dos hubs:

- Total de materiais = materiais distintos associados que possuem conteúdo consultável
  localmente, no escopo do filtro. Versões, formatos, idiomas de legenda, papéis e
  ocorrências não aumentam essa contagem. Contagem de trechos/citações é outro indicador.
- Havendo dois professores cadastrados, o material aparece em ambos os hubs; na
  pesquisa combinada, aparece uma vez, com todas as ocorrências pertinentes acessíveis.
- Relação apenas com metadados, sem conteúdo local disponível, pode aparecer no
  catálogo com essa indicação, mas não entra no total de materiais disponíveis offline.
- Importação/remoção de arquivos e atualização dos vínculos devem refletir nos totais.
  Contagens são consultas derivadas; se houver cache ou resumo exportado, ele é
  reconstruível e nunca substitui as relações como fonte da verdade.
- Um professor não recebe todos os temas/passagens como atributos pessoais por estar
  associado ao material. O hub pode mostrar conexões através dos materiais, com esse contexto.

## 8. Passagens durante a reprodução

O player usa as ocorrências temporais já preparadas para a versão/arquivo reproduzido.
Mostrar as citações da posição atual e uma lista limitada das próximas, ordenada por
tempo de início. Um painel lateral no desktop e uma área expansível no celular são
opções a definir na etapa de UI, sem mudar os dados.

- Ocorrências com início e fim conhecidos podem ser destacadas durante seu intervalo;
  múltiplas passagens ou ocorrências simultâneas permanecem acessíveis.
- Quando só houver início, mostrar um evento de citação naquele tempo ou a última
  citação alcançada, sem inventar que permanece ativa até a próxima.
- Clicar na passagem abre a Bíblia; clicar no tempo permite ir à ocorrência no material.
  Avançar, retroceder e retomar devem recalcular a posição atual e a fila de próximas.
- A transcrição acompanha o tempo reproduzido usando a mesma faixa VTT que fornece
  a leitura do contexto. Permitir navegar pelas marcações de relatos/testemunhos,
  citações internas e retomadas, preservando a sequência completa.
- Citações repetidas permanecem na sequência; não deduplicar a lista por versículo.
- Uma referência ao material inteiro ou a uma página sem alinhamento temporal pode
  aparecer como relacionada, mas não como próxima citação com tempo inventado.
- Áudio e vídeo derivados podem compartilhar a sequência somente quando tiverem
  linha do tempo equivalente ou mapeamento explícito. Cortes/edições exigem alinhamento.
- Preparar a sequência uma vez por versão e consultar apenas a vizinhança do tempo
  atual. Atualizar a UI nos eventos do player e mudanças relevantes, sem varrer o
  acervo, executar IA ou manter uma simulação/timer contínuo com reprodução pausada.

Identificação de participantes é independente dessa sequência: o sistema sabe que
o trecho cita a passagem sem precisar identificar quem está falando.
