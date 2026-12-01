# Extração de materiais integrada — T14

**Escopo vigente desde 30/11/2026.** Materiais abre uma pasta do PC para assistir a uma gravação e exportar cortes verticais legendados durante a reprodução. Baixar mídia oferece vídeo ou somente áudio, com as faixas VTT disponíveis. A categorização por IA, a consulta por JSON e os vínculos de materiais descritos no histórico saíram do aplicativo. Ver [player e cortes](cortes-verticais.md).

Em 13/11/2026, o usuário solicitou integrar `tools/material-extraction` como feature
do aplicativo e baixar somente transcrições em Português (Brasil), preservando a
restante lógica. Essa decisão substitui a separação da obtenção em uma aplicação
independente. A categorização por Codex e a importação para consulta continuam com
seus contratos e etapas próprios; a extração não instala automaticamente materiais
na biblioteca SQLite.

## Entrega

**Extrair materiais**, na barra da área de estudo e no menu de cada painel, abre
uma aba organizável e persistente. Acionar novamente o botão ativa a mesma aba.
É possível mover a aba sem reiniciar a sessão. Ao dividir um painel de extração,
a nova divisão abre uma Bíblia, preservando uma única sessão de obtenção na UI.

A aba contém os mesmos controles de links, expansão/seleção de playlists, áudio
original ou MP3 64/128/192/256/320, vídeo opcional até 360/480/720/1080p ou melhor,
pasta de destino, consulta/estimativa antes da confirmação, progresso por arquivo,
resumo, log limitado a 200 eventos recentes e cancelamento. O seletor de pasta usa diálogo nativo pelo plugin oficial do Tauri, sem conceder
acesso genérico ao shell ou ao sistema de arquivos no frontend.

Mantidos no serviço Python: lotes sequenciais e deduplicação, nova revisão por
execução, manifestos/hashes/proveniência, mídia original/MP3/vídeo, arquivos parciais,
VTT bruto mais cópia legível e mapa, espera cancelável de cinco segundos por faixa
e interrupção no primeiro HTTP 429. Todo VTT é preparado automaticamente após o download, preservando bruto, cópia
legível e mapa. A seção manual foi retirada da aplicação a pedido do usuário em
14/11/2026, incluindo comandos, eventos e seletores de VTT da ponte nativa.

A seleção continua voltada a **português do Brasil**. Na correção de 14/11/2026,
foi reproduzido o erro do vídeo `3RCNEcRH89o`: os metadados dizem `language: pt-BR`,
mas a transcrição automática original aparece como `pt-orig` e `pt`, sem `pt-BR`.
O filtro literal retornava zero faixas. A prioridade agora é `pt-BR`, `pt-orig`,
`pt`, por origem publicada/automática; os códigos genéricos são aceitos somente
quando o idioma informado para o vídeo é brasileiro. Aliases da mesma origem
não são baixados em duplicidade; traduções genéricas e `pt-PT` ficam excluídas.
Sem evidência brasileira, a faixa genérica continua indisponível.

O código de origem permanece em `language`, `source_language` e `track_id`.
`language_selection` registra idioma solicitado, base da escolha (`track_language`
ou `video_language`) e o idioma informado para o vídeo; não há renomeação de
`pt` para `pt-BR`. A política solicitada permanece `["pt-BR"]`. Publicadas e
automáticas continuam em pastas distintas. A ausência de uma faixa é mostrada
na estimativa e no log; uma falha ao preparar a cópia deixa a extração parcial,
preservando o VTT bruto e explicando o motivo.

## Arquitetura e ambiente

- `features/extraction/application/ports/MaterialExtractor.ts` define solicitações,
  eventos e a sessão recebida pela UI, sem dependência de plataforma.
- `features/extraction/ui/MaterialExtraction.tsx` controla a apresentação. O adaptador
  `infrastructure/extraction/TauriMaterialExtractor.ts` valida os eventos em execução.
- `src-tauri/src/extraction.rs` inicia apenas o módulo Python fixo incluído nos
  recursos, sem shell; controla stdin, encaminha JSONL por Channel e abre diálogos.
  Os planos completos e URLs temporárias ficam no Python, sem ir para o React.
- `material_extraction/bridge.py` coordena a sessão e chama os mesmos `MaterialService`,
  `ProcessRunner` e o armazenamento que prepara `create_readable_vtt` automaticamente. Tkinter não é importado pela feature.
  Fechar a aba ou sair do aplicativo fecha stdin; Python cancela o trabalho,
  preserva a revisão parcial e encerra os subprocessos, incluindo FFmpeg.
- Os `.py` e `requirements.txt` são copiados como recursos do Tauri também com
  `bundle.active: false`. A entrada Tkinter antiga permanece por compatibilidade.

As preferências de destino da feature ficam em `extraction-settings.json` nos dados
locais do app; a preferência antiga pode ser lida na transição. O extrator não
inicia rede nem indexação ao abrir uma aba: rede somente ao consultar/baixar links.
O processo aguarda comandos, sem polling da UI.

Este incremento reutiliza **Python 3.11+, yt-dlp 2026.8.19, FFmpeg/ffprobe e Deno**
do computador. O runtime Python não foi incorporado ao executável. `TBS_EXTRACTION_PYTHON`
permite escolher o interpretador de um ambiente virtual. A distribuição autônoma
com runtime é trabalho de empacotamento posterior. No Android, a aba informa que a extração exige o aplicativo de computador; não se declara implementação móvel desta ponte.

Referências técnicas consultadas: [Channels](https://v2.tauri.app/develop/calling-frontend/),
[recursos empacotados](https://v2.tauri.app/develop/resources/) e
[diálogos oficiais](https://v2.tauri.app/plugin/dialog/).

## Correção da transcrição em 14/11/2026

O manifesto da execução informada pelo usuário, em
`~/Downloads/youtube-3RCNEcRH89o/extractions/20261114T212835Z-71abcf2e9d8a`, registrava
`source.language: pt-BR`, `transcripts_requested: 0`, áudio/vídeo presentes e
estado parcial. A consulta real dos metadados confirmou `pt-orig` e `pt` como
aliases da faixa automática original, sem uma entrada `pt-BR`. Dois testes de
regressão falharam antes da correção e passaram depois.

A nova execução de verificação baixou somente uma transcrição (`pt-orig`), sem
áudio/vídeo, em `/tmp/tbs-transcript-real-3mj73rkf`. O manifesto
`20261114T213642Z-2f40ca81279b` terminou `complete`, sem issues e sem HTTP 429:

| Arquivo | Bytes | Resultado |
| --- | ---: | --- |
| `content.pt-orig.vtt` | 607.819 | Fonte preservada. |
| `content.pt-orig.readable.vtt` | 123.605 | Preparada automaticamente no download. |
| `content.pt-orig.readable.json` | 301.700 | Mapa da derivação e hashes. |

Os três hashes SHA-256 e o vínculo entre fonte, cópia e mapa foram conferidos;
3.869 cues originais produziram 1.935 cues legíveis. Os arquivos da extração
anterior nos Downloads não foram alterados. Não é preciso
baixar novamente as mídias para obter o VTT: selecione **Não baixar áudio** e
**Não baixar vídeo**. O download mantém revisões novas, como antes.
O aviso da dependência sobre impersonação indisponível não impediu esse teste;
não foi adicionada dependência nem contornado bloqueio do serviço.

## Verificações

Verificações da integração e desta correção em 13–14/11/2026 no Fedora 44, Node 24.22.1, Python 3.14 e WebKitGTK nativo.
As fixtures são autorais e temporárias; nenhum novo material externo foi baixado.

- `npm run check` e `npm run build`: tipagem estrita, lint sem avisos e frontend.
- `node --test tests/*.test.mjs`: três suítes, incluindo restauração e movimentação
  da aba de extração.
- `cargo fmt --check`, Clippy com `--all-targets -- -D warnings` e `cargo test --locked`:
  13 testes nativos, incluindo SQLite, migrações e transporte com sockets locais.
- `PYTHONPATH=tools/material-extraction python3 -B -m unittest discover -s tools/material-extraction/tests -v`:
  44 testes aprovados do núcleo, bridge e GUI legada; o teste real de yt-dlp/FFmpeg usa HTTP local,
  incluindo 429 e cancelamento. Resultados finais registrados no plano.
- `cargo tauri build --debug --no-bundle`: executável com recursos Python copiados,
  compilado na janela normal e com configuração nativa de 380 px, sem instalador.
  Persiste o aviso preexistente do identificador `.app` para macOS.

Automação nativa, com o mesmo isolamento de rede usado no projeto:

```bash
export PATH="/tmp/tbs-node24/node-v24.22.1-linux-x64/bin:$HOME/.cargo/bin:$PATH"
GDK_BACKEND=x11 bwrap --unshare-net --bind / / --dev-bind /dev /dev \
  node tests/extraction-fedora.mjs
GDK_BACKEND=x11 TBS_EXTRACTION_FIXTURE=1 \
  bwrap --unshare-net --bind / / --dev-bind /dev /dev node tests/extraction-fedora.mjs
```

A primeira usa a ponte real, validando ambiente/recursos, idioma mostrado, opções,
links inválidos, ausência da seção manual e reabertura.
A segunda troca somente a fonte remota por `tests/fixtures/extraction_service.py`,
com o mesmo serviço de gravação: seleção/deduplicação de playlist, estimativa antes
do download, manifesto/arquivos de ambas as origens, resolução de `pt-orig`, cópia legível
e mapa preparados automaticamente e cancelamento da seleção.
O teste sintético não simula disponibilidade ou restrições atuais do YouTube;
o download real descrito acima verifica a faixa do vídeo relatado nesta data. Campos/controles
recebem ações WebDriver; o preenchimento de múltiplos links usa espaço porque o
WebKitWebDriver removeu quebras de linha em `setValue`. Quebras reais são cobertas
na suíte Python. Capturas ficam em `/tmp/tbs-extraction-evidence`.

A extração foi aprovada na janela nativa de 380 px e com fonte a 200%, sem
transbordamento horizontal. A regressão `tests/workspace-fedora.mjs` passou offline
com a fixture sintética, incluindo materiais, player, Bíblias e persistência.

A regressão adicional `tests/reader-fedora.mjs` passou offline, incluindo busca,
fonte, créditos, cobertura, retomada, falha induzida de banco e janela de 380 px
com texto a 200%. A sequência de ponteiro `performActions` bloqueou o WebDriver
nas primeiras tentativas; o teste passou a usar o comando de clique do próprio
WebDriver, preservando a verificação de que o centro do controle está acessível.
Nenhuma lógica do leitor foi alterada. A janela estreita usa o executável fornecido
em `TBS_NARROW_BINARY`, pois o redimensionamento pelo driver não funcionou aqui.
O erro `no such table: verse_search` da execução aprovada é deliberado no teste.

```bash
GDK_BACKEND=x11 TBS_NARROW_BINARY=src-tauri/target/debug/the-bible-system-extraction-narrow \
  bwrap --unshare-net --bind / / --dev-bind /dev /dev --setenv TBS_OFFLINE 1 \
  node tests/reader-fedora.mjs
```

O [plano](plano-implementacao.md) registra a entrega e seus limites. Seleção de arquivos
por caminho foi automatizada; a interação com o diálogo nativo fica para conferência
manual. Windows, APK e Galaxy A20 não foram validados; os testes de 380 px continuam
sendo desktop. Não houve execução de IA, commit ou push. O teste real da correção está registrado abaixo.

Para gerar a variação estreita sem perder o executável padrão, na raiz do projeto:

```bash
cp src-tauri/target/debug/the-bible-system src-tauri/target/debug/the-bible-system-extraction-wide
cargo tauri build --debug --no-bundle --config tests/tauri-narrow.conf.json
cp src-tauri/target/debug/the-bible-system src-tauri/target/debug/the-bible-system-extraction-narrow
cp src-tauri/target/debug/the-bible-system-extraction-wide src-tauri/target/debug/the-bible-system
GDK_BACKEND=x11 TBS_EXTRACTION_NARROW=1 \
  TBS_BINARY=src-tauri/target/debug/the-bible-system-extraction-narrow \
  bwrap --unshare-net --bind / / --dev-bind /dev /dev node tests/extraction-fedora.mjs
```

Os executáveis ficam no mesmo diretório para resolver os mesmos recursos Python.
A janela normal foi restaurada ao final desta execução.

## Abrir e conferir manualmente

Neste Fedora, o executável compilado e as dependências já estão disponíveis:

```bash
cd '/home/matheus/Documents/Projects/The Bible System'
./src-tauri/target/debug/the-bible-system
```

Clique em **Extrair materiais**, escolha a pasta, cole seus links e consulte os
formatos. Ajuste os vídeos das playlists e confirme em **Baixar materiais** depois
de conferir a estimativa. Todo VTT baixado é preparado automaticamente; confira os arquivos `.readable.vtt`
e `.readable.json` ao lado do bruto. Para obter só a transcrição, escolha **Não baixar áudio**
e **Não baixar vídeo**, mantendo VTT marcado.
O destino continua acessível pelo gerenciador de arquivos; os materiais extraídos
aguardam sua preparação/categorização e futura importação.

Para recompilar com o ambiente deste desenvolvimento:

```bash
cd '/home/matheus/Documents/Projects/The Bible System'
export PATH="/tmp/tbs-node24/node-v24.22.1-linux-x64/bin:$HOME/.cargo/bin:$PATH"
cargo tauri build --debug --no-bundle
./src-tauri/target/debug/the-bible-system
```

Em outro PC, use Node conforme `.nvmrc`, os pré-requisitos Tauri e as dependências
Python no [guia do núcleo](../tools/material-extraction/README.md). O caminho de
Node em `/tmp` acima pertence somente a este ambiente.
