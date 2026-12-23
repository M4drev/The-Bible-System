# T09 — Consulta local dos materiais

> Registro histórico. O [escopo vigente](../escopo.md) orienta o trabalho atual.

Atualização de 13/11/2026: Assuntos foi removido da skill e do aplicativo, e o
conteúdo de `tests/pastor-daniel-arquivos` foi apagado a pedido do usuário.
As execuções, contagens e referências ao piloto abaixo são registros históricos.
O contrato ativo é v2; ver [simplificação e verificações](simplificacao-assuntos.md).

## Material instalado em 21/11/2026

A pedido do usuário, a nova `tests/pastor-daniel-arquivos/categorization.json` foi
preparada para o mecanismo existente da T09, sem reexecutar a IA, sem aplicar as
correções históricas da outra análise e sem alterar os bytes do JSON recebido.

- SHA-256 da análise: `acc4ad5651f27e48582b34dc69e6260b63b1e8901617d0356a69911035339f4c`.
- Revisão de consulta: `tbs:consultation:acc4ad5651f27e48582b34dc69e6260b63b1e8901617d0356a69911035339f4c`.
- 1 material, 1.935 cues, 6 contextos, 188 marcações, 163 ocorrências e 216 alvos.
- Áudio MP3 de 54.858.285 bytes e vídeo MKV de 132.987.651 bytes; ambos correspondem
  aos hashes do manifesto da obtenção `20261114T221629Z-306d112af7e0`.

Foi gerado apenas `consultation.json` na pasta privada do material. Ele conserva
fonte, processamento, contextos, marcações, ocorrências, professores e vínculos
exatamente como no JSON original, resolve os cues pelo VTT validado e referencia
as mídias pelos caminhos locais. O ID deriva do hash da análise, para reexecução
idempotente. A pasta e seus conteúdos continuam ignorados pelo Git.

O schema v2, relações, hashes, VTT, manifesto e mapa foram revalidados pelo
`validate.py`; os 216 endereços estão disponíveis na BLIVRE. Continuam como
sugestões sem correspondência de versificação confirmada, sem conferência nova
da fala e com alinhamento de mídia declarado `unverified`. Permissões de
redistribuição permanecem não verificadas.

A instalação usa o próprio comando nativo `open_material_library`, com
`TBS_MATERIAL_PILOT` apontando à pasta indicada, na biblioteca real do usuário.
Antes da operação ela tinha zero revisões; foi preservado um backup SQLite em
`/tmp/tbs-library-before-install-20261121.sqlite3`. Nenhuma tabela foi alterada
por SQL avulso. A instalação existente faz a validação e a transação.

Verificação no executável Tauri do Fedora, isolado da rede externa por Bubblewrap:
catálogo com os seis contextos, busca textual por **Deus**, abertura de contexto,
reprodução separada de áudio e vídeo com avanço real do tempo e reabertura com
novo processo **sem `TBS_MATERIAL_PILOT`** aprovadas. As instalações repetidas
mantiveram uma revisão, 1.935 cues, seis contextos, 188 marcações, 163 ocorrências,
216 alvos, uma pessoa e duas mídias no banco. O hash do JSON original permaneceu
idêntico. A automação pontual ficou em `/tmp/tbs-install-material.cjs`, fora do
código distribuído; não modifica dados pessoais de feedback.

Após a instalação, o SQLite conserva os textos e vínculos; não é necessário
configurar a variável para as próximas aberturas. As mídias permanecem na pasta
original e precisam ser mantidas nesse caminho para reprodução. A sincronização
da fala desta nova faixa não foi certificada; os avisos da análise permanecem.
Não houve alteração de código, importador geral da T10, novo download ou IA.
Por ser uma operação de dados, não foram repetidos build, tipagem, lint ou suites
de código; a verificação pertinente é a validação do pacote e o Tauri real.
Windows e Android não foram testados.

Para abrir a biblioteca instalada:

```bash
cd '/home/matheus/Documents/Projects/The Bible System'
env -u TBS_MATERIAL_PILOT ./src-tauri/target/debug/the-bible-system
```

Abra **Materiais → Acervo**, selecione **A força que vem do inexplicável** e
use **Abrir contexto**. O material está associado a Daniel Lopez conforme os
metadados conhecidos. Abaixo permanece o histórico da entrega antiga.

## Navegação por material e contexto

O **Acervo** é a entrada inicial da aba **Materiais**. Cada item representa uma
fonte completa e usa a identidade do material. Áudio e vídeo da mesma pregação
aparecem juntos. Ao clicar no título, o aplicativo carrega uma página de contextos
da revisão atual. Se houver revisões anteriores, elas ficam disponíveis na mesma
tela. **Voltar ao acervo** retorna à lista de materiais.

Cada contexto mostra o título, o resumo e o intervalo na fonte. **Abrir contexto**
abre a aba de estudo e posiciona o player no trecho selecionado. **Comparar ao
lado** permite consultar dois contextos ao mesmo tempo. A busca global fica em
**Buscar conteúdos** e conserva os filtros de passagem, professor e revisão.

No Fedora 44, o teste offline com a pregação de Daniel Lopez confirmou uma
entrada com áudio e vídeo, seis contextos e abertura do player pelo primeiro
contexto. A automação do workspace verificou uma fonte sintética com dois
contextos, retorno ao acervo, busca, mídia e o fluxo em janela de 380 px com
texto a 200%. A suíte Rust verificou o isolamento da consulta entre dois
materiais e entre a revisão atual e uma anterior. Passaram tipagem, lint, build,
três suítes Node, 14 testes Rust, Clippy e os builds nativos de ambas as larguras.

Iniciada com autorização do usuário em 13/11/2026. O incremento usa exclusivamente
o piloto local da T08; não obtém novos materiais nem implementa a importação geral
da T10. O estado da tarefa está no [plano](plano-implementacao.md).

## Decisões confirmadas nesta etapa

O usuário autorizou uma revisão local, preservando o JSON original: retirar os
aliases que confundiam temas opostos, corrigir os dois intervalos de 1 Coríntios 12
e reconstruir explicitamente a proveniência a partir dos arquivos verificáveis.
O manifesto reconstruído não é apresentado como original. A decisão não identifica
a licença do conteúdo nem comprova o alinhamento das mídias.

Também autorizou consultar a BLIVRE pelo endereço sugerido, com **correspondência
não verificada** visível nos dois sentidos. A numeração não é registrada como
equivalência entre edições. Edição citada e versificação continuam desconhecidas;
aprovação pessoal tampouco transforma uma candidata em citação confirmada.

## Revisão rastreável do piloto

[revise_pilot.py](../../tools/transcript-categorization/revise_pilot.py) aplica somente
as [correções auditadas](../../tools/transcript-categorization/pilot-corrections.json),
vinculadas ao SHA-256 do JSON da T08. Outro arquivo é recusado, sem aplicar correções
por coincidência de ordinais. O diretório de destino deve ser novo.

O resultado conserva `categorization.original.json` e `manifest.observed.json`,
copia VTT bruto/legível e mapa e gera `manifest.json` marcado `local_reconstruction`,
`categorization.json`, `revision.json` e `consultation.json`. Este último é a entrada
restrita do piloto; não é o formato geral de pacote da T10. Mídias não são copiadas:
o inventário registra o caminho local, tamanho, hash observado e alinhamento pendente.

Não houve nova análise por IA. `processing` conserva a identidade da execução
original; `revision.json` identifica a intervenção manual, base, antes/depois,
hashes e resultado da validação. Alvos modificados recebem novos IDs. Os assuntos
opostos foram retirados dos aliases, sem criar associações temáticas sem revisão.

Revisão usada nos testes: `tests/pastor-daniel-arquivos/t09-revision-02`.

- ID manual: `tbs:manual-revision:6b5481040214452a977bd8791f5cca5e`.
- SHA-256 de `categorization.json`: `a0b23fef6d7d68a91a60b35c93962476a2c4a61f5e8094e62c7270e1009bd8e4`.
- SHA-256 de `consultation.json`: `b13e7e7a6dff8d97d6220361d0b7f4d03612c43838952b0918cb8f446e96f954`.
- 1.935 cues, 8 contextos, 187 marcações, 164 ocorrências, 227 alvos.
- 1 Coríntios 12:10 substitui o primeiro intervalo; 12:8 e 12:10 são componentes
  distintos no segundo, sem incluir 12:9.
- Validação completa da revisão aprovada, com manifesto declarado reconstruído.
  Isso não muda a reprovação histórica do JSON original nem certifica exaustividade.

Todos os arquivos desse diretório continuam excluídos do Git: permissão de
redistribuição não verificada. O código e as fixtures sintéticas não incluem a fala.

Para preparar outra revisão, escolhendo um destino ainda inexistente:

```bash
cd '/home/matheus/Documents/Projects/The Bible System'
python3 tools/transcript-categorization/revise_pilot.py \
  --source-root tests/pastor-daniel-arquivos \
  --output tests/pastor-daniel-arquivos/t09-revision-03
python3 tools/transcript-categorization/validate.py \
  tests/pastor-daniel-arquivos/t09-revision-03/categorization.json \
  --source-root tests/pastor-daniel-arquivos/t09-revision-03 \
  --corpus content/packages/blivre
```

## Integração e comportamento

A [migração 0004](../../src-tauri/migrations/0004_material_consultation.sql) acrescenta
materiais/revisões, cues, contextos, marcações, ocorrências, alvos, professores,
temas, vínculos e mídias ao mesmo SQLite do leitor. Preferências e BLIVRE são
preservadas. O feedback pessoal fica em tabela separada dos dados do pacote.

`TBS_MATERIAL_PILOT` indica a revisão a instalar. O adaptador valida formato,
identidades, dependências, seletores, cobertura e hashes, confronta a consulta
normalizada com a categorização e confere os cues contra o VTT. Instala registros
e índices em transação; falha conserva a biblioteca anterior. A mesma revisão
é idempotente; outra saída com a mesma identidade é conflito. Revisões anteriores
permanecem disponíveis para consulta/comparação. Sem a variável, os dados já
instalados continuam disponíveis. Não há importação arbitrária pela interface.

A busca usa FTS5 em transcrição e metadados — títulos, resumos, professores,
assuntos e aliases pertinentes ao contexto. Os termos do usuário são literais,
sem executar sintaxe SQL/FTS. Há filtros combináveis de professor, assunto,
livro/capítulo/versículo e revisão. Resultados são agrupados por material/contexto,
com motivo, fonte e evidência; 20 resultados por página. O padrão é Todos, com
explicações primeiro. Menções, relatos e relacionados preservam a fala contínua.

O leitor apresenta materiais pela passagem; o contexto permite voltar à BLIVRE
pelo endereço sugerido. Referências principais, apoios, candidatas, alternativas
e componentes permanecem distintos. A fala é resolvida dos cues armazenados uma
vez a partir do VTT exato, com páginas de 80 cues, marcações e retomadas.

Os hubs derivam contagens de materiais distintos com texto instalado, sem contar
arquivos ou repetições como novas obras. Associação do professor não atribui falas.
Assuntos mostram escopo e evidência. A comparação abre dois contextos/revisões,
sem classificar interpretações. O piloto real tem somente um material e uma faixa;
os casos com dois professores e reprocessamento usam fixtures sintéticas.

O feedback aprova, indica correspondência incorreta ou desfaz a avaliação por alvo.
A chave considera material/versão/faixa, hash do VTT, seletor, natureza, modo e
alvo. Reinstalação preserva o registro; evidência alterada não herda aprovação.
Não se altera a fonte, a candidata ou a revisão global.

## Reprodução local e limites

A conferência encontrou hashes de áudio/vídeo diferentes dos declarados no
manifesto observado. O inventário registra os bytes atuais, sem atribuí-los
silenciosamente à obtenção histórica:

| Arquivo | Tamanho | Formato observado |
| --- | --- | --- |
| Áudio | 54.858.285 bytes | MP3, duração informada pelo ffprobe 3.428,577 s |
| Vídeo | 132.987.651 bytes | Matroska, AV1 + Opus, duração informada 3.428,601 s |

Essas durações, isoladamente, não comprovam sincronização com o VTT. Após testar
o aplicativo, o usuário confirmou que o texto acompanha o áudio; o registro
dessa observação está abaixo. A faixa preparada identifica idioma e natureza,
separando publicada, automática e origem desconhecida.

O WebKitGTK recusou o protocolo `asset://` com erro de mídia 4. Foi adotado um
[adaptador local](../../src-tauri/src/media_stream.rs) que abre sob demanda um endpoint
HTTP em `127.0.0.1`, porta aleatória e token aleatório por sessão, expondo apenas
o arquivo escolhido e previamente conferido por hash. Não aceita caminhos pela
URL, limita sessões/requisições e suporta GET/HEAD e um intervalo de bytes.
O tamanho é explícito; o corpo é lido em fluxo, sem carregar a mídia inteira.
Fechar/trocar o player revoga a URL e cancela a leitura. Sem reprodução, não há
timer simulando o avanço. A timeline consulta o instante e as próximas oito
ocorrências, preservando repetições, sobreposições e lacunas.

As dependências novas são `tiny_http` (servidor HTTP), `http-range` (validação de
intervalos) e `getrandom` (tokens), com versões fixas e lockfile. A CSP permite
somente mídia no loopback; não foi aberto acesso geral a arquivos. A falha que
motivou o adaptador também é relatada em
[tauri#3725](https://github.com/tauri-apps/tauri/issues/3725) e
[tauri#15472](https://github.com/tauri-apps/tauri/issues/15472).

## Conferência de alinhamento solicitada pelo usuário

O usuário escolheu conferir o alinhamento antes de encerrar a T09. Depois de
abrir o aplicativo, informou em 13/11/2026 que o texto estava sincronizado com o áudio
e solicitou a operação de intuitividade descrita no
[registro de UX](operacao-intuitividade-t09.md). Essa é uma observação manual
do piloto; não é reconhecimento automático de fala nem certificação de cada cue.

O [auxiliar de correlação](../../tools/transcript-categorization/check_media_alignment.py)
compara as faixas de áudio das duas mídias em janelas de 30 s, a 8 kHz mono, com
faixa de deslocamento de ±2 s. Processamento sequencial, memória limitada à janela,
cancelável por Ctrl+C; depende de ffmpeg/ffprobe e NumPy 2.4.6, já disponível neste
ambiente. A [dependência opcional](../../tools/transcript-categorization/requirements-alignment.txt)
não integra o aplicativo nem a preparação estrutural da T08.

Resultado local: `tests/pastor-daniel-arquivos/t09-media-correlation.json`.
Foram processadas 115 janelas, cobrindo a duração comum de 3.428,577 s. Em 114
janelas o coeficiente foi de pelo menos 0,995866; deslocamento de −20 ms na
janela inicial e de aproximadamente +1 ms nas demais (mediana +1 ms).
A última janela, de 8,577 s, foi silenciosa/não verificável e não recebeu
aprovação por ausência de sinal. As durações dos contêineres diferem em 23,75 ms.

Essa evidência sustenta forte correspondência temporal entre áudio e vídeo nas
janelas mensuráveis. **Não reconhece palavras e não certifica a fala do VTT.**
Não há reconhecedor de fala/modelo local instalado; nenhum serviço externo foi usado.

Foram preparados sete WAV mono de 12 s em
`tests/pastor-daniel-arquivos/t09-alignment-review`, nos tempos 0, 600, 1.200,
1.800, 2.400, 3.000 e 3.395 s do MP3. `samples.json` registra hashes do áudio,
VTT e derivados, seletores e status pendente. O `README.md` local apresenta
os horários absolutos/relativos e o texto esperado, com links para ouvir.
A resposta posterior do usuário confirmou a sincronização observada na aplicação.
Não afirmou ter conferido individualmente as sete amostras. Por isso os artefatos
de preparação e seu status histórico permanecem intactos, sem aprovação fabricada.
O acompanhamento dentro do player fica ligado por padrão e pode ser desligado em CC;
notas da fonte são apresentadas como incertezas registradas na preparação.

Para repetir a comparação, usar um destino novo:

```bash
python3 tools/transcript-categorization/check_media_alignment.py \
  --audio tests/pastor-daniel-arquivos/audio/content.mp3 \
  --video tests/pastor-daniel-arquivos/video/content.mkv \
  --output tests/pastor-daniel-arquivos/t09-media-correlation-nova.json
```

## Verificações e estado

A apresentação empilhada foi substituída em 13/11/2026 pela área de estudo com
abas e painéis, a pedido do usuário. Os resultados finais dessa implementação
estão no [registro de UX e testes](operacao-intuitividade-t09.md), que substitui
as instruções da interface anterior. O núcleo continua sendo a mesma consulta
SQLite, a mesma revisão rastreável e os mesmos vínculos.

Verificações do núcleo no Fedora 44, com Node 24.22.1 e Tauri 2.12.5: 20 testes
Python de categorização/revisão, três de correlação, cinco de preparação bíblica
e 12 testes Rust aprovados. O validador completo do pacote reconstruído aprovou
1.935 cues e 227 alvos disponíveis; todos permanecem sem mapeamento de versificação.
`cargo fmt`, `cargo check`, `cargo clippy --all-targets -- -D warnings`, tipagem, lint
e build foram conferidos. Os testes gráficos finais e seus limites estão no registro
de UX; resultados anteriores não substituem sua execução.

O WebDriver não redimensiona a janela neste ambiente. A regressão estreita utiliza
o mesmo código compilado com a [configuração de 380 px](../../tests/tauri-narrow.conf.json),
sem emular o viewport em um navegador. Ao final, o executável usual é recompilado
com a configuração normal.

Não houve nova verificação da ferramenta T14, que não foi modificada. Windows,
APK e A20 não foram exercitados. Nenhum commit/push foi realizado nesta etapa.

Para repetir as automações no Fedora, sem outro teste manual usando a janela:

```bash
cd '/home/matheus/Documents/Projects/The Bible System'
. "$HOME/.cargo/env"
export PATH=/tmp/tbs-node24/node-v24.22.1-linux-x64/bin:$PATH
npm run desktop:build -- --debug --no-bundle --config tests/tauri-narrow.conf.json -- --locked --offline -j 2
cp -p src-tauri/target/debug/the-bible-system /tmp/tbs-t09-narrow
npm run desktop:build -- --debug --no-bundle -- --locked --offline -j 2
GDK_BACKEND=x11 TBS_NARROW_BINARY=/tmp/tbs-t09-narrow \
  bwrap --unshare-net --bind / / --dev-bind /dev /dev --setenv TBS_OFFLINE 1 \
  node tests/reader-fedora.mjs
GDK_BACKEND=x11 TBS_MATERIAL_PILOT="$PWD/tests/pastor-daniel-arquivos/t09-revision-02" \
  bwrap --unshare-net --bind / / --dev-bind /dev /dev --setenv TBS_OFFLINE 1 \
  node tests/workspace-fedora.mjs
GDK_BACKEND=x11 TBS_BINARY=/tmp/tbs-t09-narrow TBS_WORKSPACE_NARROW=1 \
  TBS_MATERIAL_PILOT="$PWD/tests/pastor-daniel-arquivos/t09-revision-02" \
  bwrap --unshare-net --bind / / --dev-bind /dev /dev --setenv TBS_OFFLINE 1 \
  node tests/workspace-fedora.mjs
```

## Abrir e conferir manualmente

Com o build disponível e a revisão local acima presente:

```bash
cd '/home/matheus/Documents/Projects/The Bible System'
env -u TBS_MATERIAL_PILOT ./src-tauri/target/debug/the-bible-system
```

Use a aba **Materiais**, ou **Bíblia → Josué → capítulo 1 → Materiais relacionados**.
**Abrir contexto** cria uma aba dedicada com áudio preparado, sem iniciar o som.
**Vídeo** alterna a mídia mantendo a posição; **CC** controla a fala dentro do player.
Arraste abas para o centro ou bordas de outro painel, ajuste as divisórias ou use
**⋯** para organizar. **＋ Bíblia** e **＋ Materiais** adicionam abas; **□** amplia o
painel. Consulte as informações com rolagem independente e reabra para conferir a disposição.
