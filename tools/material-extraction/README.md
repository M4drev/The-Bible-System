# Material Extraction

Ferramenta independente, em Python/Tkinter, para obter materiais do YouTube.
Não faz categorização por IA nem importa arquivos no aplicativo The Bible System.

## Abrir

No Fedora deste desenvolvimento, Python, Tkinter, yt-dlp, FFmpeg/ffprobe e Deno
já estão disponíveis. Execute:

```sh
cd "/home/matheus/Documents/Projects/material-extraction"
python3 -m material_extraction
```

A entrada anterior `python3 yt_mp3_gui.py` continua funcionando.

Em outro ambiente, use Python 3.11 ou posterior e instale Tkinter pelo gerenciador
do sistema, FFmpeg/ffprobe e Deno no PATH. Instale as dependências em um ambiente virtual:

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
python -m material_extraction
```

A versão direta do yt-dlp foi fixada na versão disponível e testada neste Fedora.
Atualizações futuras devem atualizar `requirements.txt` e `pyproject.toml` juntas e
repetir os testes. O extra `default` instala os componentes EJS do yt-dlp.
O pacote também oferece a entrada `material-extraction` quando instalado com pip.

## Usar

1. Cole um ou vários links de vídeos/playlists, inclusive dentro de um texto.
2. Escolha áudio original, sem reconversão, ou MP3 de 64, 128, 192, 256 ou 320 kbps.
   Aumentar o bitrate não recupera qualidade ausente na fonte. Também é possível
   desativar o áudio e obter somente VTT ou vídeo.
3. Se quiser vídeo, escolha até 360p, 480p, 720p, 1080p ou a melhor resolução
   disponível. O vídeo inclui áudio; faixas separadas são unidas em MKV, sem
   reconverter os codecs. Quando o formato já contém as duas faixas, o contêiner
   original pode ser mantido. “Até” limita a altura: a resolução real pode ser menor.
4. Mantenha VTT marcado para obter somente **português, espanhol e inglês**,
   incluindo variantes como `pt-BR`, `pt-PT`, `es-419`, `en-US` e `en-orig`,
   em faixas publicadas, transcrições automáticas e traduções automáticas. Faixas publicadas
   não implicam revisão humana. Não é executado reconhecimento de fala para
   vídeos sem legendas. Metadados ausentes permanecem desconhecidos.
5. Escolha a pasta de destino. Para cada playlist, abre uma janela com todos os
   vídeos selecionados; ajuste com Ctrl/clique, Shift ou os botões de seleção.
   Vídeos repetidos entre links e playlists entram uma vez no mesmo lote.
6. Confira os formatos, quantidades de faixas, espaço livre e tamanhos antes de
   clicar em **Baixar materiais**. MP3 baixa a fonte e depois converte; vídeo
   ocupa espaço adicional. Legendas e algumas mídias não informam tamanho.
   Valores estimados não são limites máximos; união/conversão usa espaço temporário.
7. Consulte o resumo e o log. Falhas em vídeos ou faixas não são tratadas como
   sucesso. Erros comuns permitem continuar; **HTTP 429 interrompe o lote** para
   evitar novas solicitações durante o bloqueio. Manifestos distinguem completo,
   parcial, falha e cancelamento. Fechar a ferramenta cancela a operação em andamento.

Um link de vídeo que também contenha `list=` abre a seleção da playlist por padrão.
Desmarque a opção correspondente para tratar esse link apenas como vídeo.
Conteúdos privados, bloqueados, removidos ou que exigem autenticação podem falhar.
Não há configuração de cookies, login ou tentativa de contornar restrições nesta versão.
Transmissões ao vivo e eventos futuros são recusados até seu encerramento.

Há uma espera cancelável de **5 segundos antes de cada VTT**. As faixas fora de
português/espanhol/inglês são filtradas antes dos downloads, com preferência nessa
ordem. Em caso de 429, o resumo informa quantos vídeos não foram iniciados e o
manifesto registra os arquivos restantes sem tentativa. Não há repetição automática
das legendas após esse erro. Os arquivos prontos permanecem no destino.
Reduzir as solicitações ajuda a evitar novos limites, mas não remove um bloqueio
já ativo; aguarde antes de tentar novamente. Não existe prazo de liberação garantido.
Ver [FAQ do yt-dlp sobre 429](https://github.com/yt-dlp/yt-dlp/wiki/FAQ#http-error-429-too-many-requests-or-402-payment-required).

## Pastas e reexecução

```text
destino/
  youtube-<id>/
    extractions/
      <data UTC>-<id da extração>/
        manifest.json
        audio/content.mp3              # ou áudio original
        video/content.mkv              # quando selecionado
        transcripts/
          published/0001/content.pt.vtt
          published/0001/content.pt.readable.vtt
          published/0001/content.pt.readable.json
          automatic/0002/content.pt.vtt
```

O identificador no nome da pasta evita colisões entre títulos e mantém a pasta
estável quando o título muda. O título fica no manifesto e na interface.
Cada execução cria uma revisão nova: não sobrescreve nem pula uma revisão antiga.
Repetir um download consome espaço novamente. O histórico `.baixados.txt` do script
antigo não é usado, pois um vídeo pode precisar de novas qualidades ou legendas.
Os MP3 antigos não são movidos ou importados automaticamente.

O manifesto v1 contém ID/URL, título, descrição, canal/publicador, datas e duração
quando disponíveis, opções, formatos, IDs das faixas, idiomas, natureza conhecida,
caminho relativo, SHA-256 e tamanho dos arquivos finalizados. Canal não é atribuído
como professor ou falante. IDs dos arquivos são derivados dos bytes; IDs do material
usam o namespace `youtube:`. URLs temporárias de CDN não são gravadas no manifesto.
Faixas publicadas e automáticas do mesmo idioma têm identidades e caminhos distintos.
A política de idiomas é registrada como `transcript_language_policy: ["pt", "es", "en"]`.

O manifesto é o registro de preparação, **não** o pacote de importação da T10.
Condições de distribuição não são inferidas: a licença anunciada é preservada,
e a permissão de redistribuição fica `not_verified`. Arquivos não são distribuídos
como acervo por esta ferramenta.

## VTT original e cópia de leitura

O VTT bruto do YouTube pode conter tempos por palavra, `<c>`, `align:start`,
`position:0%` e linhas que voltam a aparecer enquanto a legenda avança na tela.
Esses elementos são válidos no WebVTT. O conversor do yt-dlp mantém o arquivo
quando ele já está no formato VTT; essa opção não elimina as repetições visuais.

Agora cada VTT obtido também produz:

- `content.pt.readable.vtt`: cópia para leitura, sem marcações visuais ou tempos
  dentro das frases. No padrão progressivo com tempos por palavra, agrega a mesma
  linha que continua em exibições consecutivas. Tempos novos, ocorrências posteriores
  e repetições dentro da fala permanecem; não há deduplicação global de frases.
- `content.pt.readable.json`: hashes da fonte e da saída, transformação versionada,
  contagens e correspondência dos trechos com os índices dos cues originais.

`content.pt.vtt` permanece intacto e preserva a informação por palavra. A cópia
de leitura usa os intervalos de exibição registrados na fonte, que podem se
sobrepor; não pretende medir novamente o início/fim da fala pelo áudio. Sem o
padrão progressivo identificado, mantém os cues separados e retira apenas marcações.
O manifesto distingue `representation: source` de `readable` e registra a derivação.
Os mapas ficam como `transcript_provenance`; não são outra faixa/idioma do material.

Para arquivos já baixados, abra **Preparar VTT local…**, escolha a fonte e um novo
destino. A operação funciona sem rede e recusa sobrescrever tanto o original quanto
uma saída existente. Também é possível usar:

```sh
python3 -m material_extraction.readable_vtt "/caminho/content.pt.vtt"
```

O comando cria `.readable.vtt` e `.readable.json` ao lado da fonte; `--output` permite
outro destino. A preparação local não reescreve o manifesto de uma extração antiga.
Fontes preservadas e cópias legíveis não definem automaticamente a escolha do VTT
canônico da futura categorização T08.

Ao cancelar, arquivos finalizados e a revisão parcial permanecem para inspeção;
arquivos `.part` não são registrados como concluídos. A próxima execução cria outra
revisão, sem retomar a anterior. Apague manualmente uma revisão descartável para
liberar espaço. Download/cancelamento roda em subprocesso para interromper também
FFmpeg; grandes mídias são transmitidas para disco e hashes são calculados em blocos.

A última pasta fica em `~/.config/material-extraction/settings.json`. Se essa
configuração ainda não existe, a ferramenta consulta a antiga `~/.yt_mp3_config.json`.
O conteúdo não executa instruções extraídas de descrições ou transcrições.

## Arquitetura e verificação

- `domain.py`: links canônicos, opções de qualidade e estimativas.
- `service.py`: preparação dos lotes e obtenção por vídeo/arquivo.
- `worker.py`: adaptador yt-dlp; consulta uma vez e usa os formatos/faixas consultados.
- `readable_vtt.py`: adaptação do parser WebVTT do yt-dlp, cópia de leitura e mapa de origem.
- `process.py`: protocolo JSON e cancelamento da árvore de processos.
- `storage.py`: revisões, manifestos atômicos e hashes.
- `gui.py` e `config.py`: interface e preferência de destino.

Não há SQL, Tauri, serviços remotos próprios, classificação teológica nem análise
por IA. Os downloads são sequenciais para limitar consumo e evitar concorrência
contra o YouTube. A interface continua disponível para cancelar.

```sh
python3 -B -m unittest discover -s tests -v
python3 -m compileall -q material_extraction yt_mp3_gui.py
python3 -m pip wheel --no-deps --no-build-isolation --wheel-dir /tmp/material-extraction-wheel .
```

O build wheel exige setuptools >=77 no ambiente. A suíte usa fixtures autorais
sintéticas e servidor HTTP em loopback; os arquivos são removidos por diretórios
temporários. Os testes de interface exigem display Tk (são indicados como ignorados
quando não há display). O cancelamento, FFmpeg e controles reais foram exercitados
no Fedora 44. Windows não foi validado.

Fontes consultadas para a integração:
[yt-dlp: formatos, legendas e API Python](https://github.com/yt-dlp/yt-dlp#readme),
[EJS e runtime JavaScript](https://github.com/yt-dlp/yt-dlp/wiki/EJS).
