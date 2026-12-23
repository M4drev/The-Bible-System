# Assistir a um material e exportar um corte

> Registro da entrega e das verificações à época. Consulte o [plano atual](../../planejamento/plano.md) para o estado das tarefas.

Na revisão de 30/11/2026, a aba **Materiais** passa a abrir a pasta de uma gravação do PC. O fluxo funciona com o vídeo, o áudio e a legenda local. A Bíblia continua disponível em seu painel.

1. Em **Baixar mídia**, cole o link do YouTube e escolha a qualidade. Para baixar apenas áudio e legenda, escolha **Não baixar vídeo**. Ao baixar o vídeo completo, o app também baixa a miniatura informada pela fonte e registra o arquivo e a URL no manifesto. A obtenção solicita as faixas VTT disponíveis em português do Brasil, preservando a distinção entre publicada e automática. O manifesto técnico do download registra fontes e falhas.
2. Em **Materiais → Abrir pasta…**, selecione a pasta que contém os arquivos. Pode ser a pasta de uma revisão do downloader, com suas subpastas de vídeo, áudio e transcrições. Se houver várias gravações, selecione a subpasta de uma delas. O material também pode vir de uma pasta comum, sem manifesto. A pasta **Cortes** fica fora da busca por fontes.
3. Durante a reprodução, clique em **Marcar início aqui** e **Marcar fim aqui**. Os campos mostram minutos e segundos, com milissegundos, como `18:58.556`. Vídeos longos usam horas, como `1:02:03.004`. Em **Texto âncora**, escreva até 160 caracteres para a parte superior do quadro. A edição fica ao lado do vídeo em painéis largos e abaixo em painéis estreitos. É possível recolhê-la ou expandir o painel de Materiais.
4. Clique em **Prévia do corte** para ver o trecho no quadro 9:16. A reprodução começa no tempo marcado e para no fim. **Voltar à gravação** recupera a posição anterior do player.
5. **Exportar MP4 com legenda** grava o intervalo em `Cortes/` dentro da pasta selecionada. A reprodução segue durante a exportação. A barra mostra a porcentagem codificada e o tempo restante estimado quando o FFmpeg já reportou avanço. O botão **Abrir pasta do corte** localiza o arquivo. Cancelar ou fechar a aba interrompe a exportação e limpa a saída temporária.

O MP4 tem H.264, 720 × 1280, 30 quadros por segundo e AAC quando há áudio. O vídeo inteiro fica centralizado entre o texto âncora e os créditos. O áudio integrado ao vídeo tem prioridade. Um vídeo mudo com arquivo de áudio separado usa esse arquivo, supondo que ambos começam no mesmo instante. A edição precisa de uma faixa temporizada. Uma pasta com apenas áudio e legenda permite ouvir e acompanhar o texto.

## Composição editorial e créditos

O fundo adapta a prancheta escura do carrossel de referência `carrousels-lazarus/index.html` e seu `DESIGN.md` ao formato 9:16. Usa carvão, textura fina, linhas de construção e acentos azuis, com IBM Plex Serif no texto âncora e no título e IBM Plex Mono no rótulo dos créditos. As fontes são empacotadas sob a SIL Open Font License. A prévia e a exportação usam a mesma composição PNG gerada localmente. [Composição](../../../tools/material-extraction/material_extraction/clip_design.py) e [licença IBM Plex](../../../tools/material-extraction/material_extraction/fonts/IBM-Plex-OFL.txt).

O título vem de `source.title` no `manifest.json`. Em pastas antigas com título e sem miniatura, o quadro mostra só o título. Para incluir uma miniatura local, salve `thumbnail.jpg`, `thumbnail.png` ou `thumbnail.webp` na pasta aberta. Em pastas sem manifesto, o app sinaliza que o título está indisponível. O preenchimento do texto âncora é opcional.

## Sincronização das legendas

O downloader solicita o VTT ao yt-dlp e dá preferência ao formato nativo da faixa. Em **Materiais**, se houver um VTT bruto e uma cópia `.readable.vtt` correspondente, o player abre o bruto. A faixa automática pode conter erros do reconhecimento de fala. [Código do download](../../../tools/material-extraction/material_extraction/worker.py) e [legendas automáticas do YouTube](https://support.google.com/youtube/answer/6373554?hl=pt-BR).

O WebVTT admite intervalos sobrepostos e marcas de tempo no texto. Antes da correção, o código descartava as marcas internas e exibia o bloco inteiro assim que começava, antecipando as palavras. Agora o texto anterior à primeira marca aparece no início do bloco, e cada parte seguinte entra no seu próprio tempo. A faixa também determina quais linhas são carregadas de um bloco para o seguinte e quando a janela fica vazia. O app aplica o limite de 15 palavras visíveis às faixas progressivas, retirando as mais antigas à medida que chegam novas palavras. O limite é uma escolha deste player baseada na referência visual. Faixas com tempos só por bloco aparecem por bloco. [Especificação WebVTT](https://www.w3.org/TR/webvtt1/#webvtt-cue-timestamp), [processamento do VTT](../../../tools/material-extraction/material_extraction/clips.py) e [relógio de reprodução do player](../../../src/features/clips/ui/ClipStudio.tsx).

O exportador usa os mesmos intervalos do player, recorta a sequência e desconta o início selecionado. O FFmpeg recebe WebVTT para preservar aspas e os demais caracteres do texto. A prévia e o MP4 usam a mesma posição sobre a imagem, tamanho de referência e margem. A quebra de linha pode variar entre WebKit e libass. A legenda gravada no MP4 muda na resolução temporal dos 30 quadros por segundo e do renderizador de legendas. [Filtro de legendas do FFmpeg](https://ffmpeg.org/ffmpeg-filters.html#subtitles-1)

O andamento usa o tempo de vídeo produzido pelo FFmpeg em relação à duração selecionada. A estimativa usa o ritmo de codificação já observado e pode variar durante o trabalho. O MP4 fica disponível depois da finalização do arquivo. [Saída de progresso do FFmpeg](https://ffmpeg.org/ffmpeg.html#toc-Advanced-options)

## Requisitos locais

O desktop usa Python com yt-dlp e Pillow, FFprobe e FFmpeg com o filtro subtitles/libass e codificador libx264 ou libopenh264. O player depende dos codecs do WebKitGTK no Fedora. As ferramentas usadas pelo download estão descritas no [guia de instalação](../../../tools/material-extraction/README.md).

## Conferência no Fedora 44

### Composição editorial do carrossel

- A automação no Tauri passou na janela padrão e na de 380 px. Verificou o texto âncora digitado, o título vindo do manifesto e a miniatura dentro do fundo da prévia 9:16. A gravação permaneceu centralizada com as legendas sincronizadas, e o MP4 foi exportado com a rede externa isolada. [Automação no Fedora](../../../tests/clips-fedora.mjs)
- O FFmpeg foi usado para conferir, em quadros decodificados do MP4, a presença do texto âncora e da miniatura nas áreas superior e inferior. Também foi feita a conferência visual de um corte da gravação local com um quadro da própria gravação como miniatura de teste. [Testes de renderização](../../../tools/material-extraction/tests/test_clips.py)
- O teste com o yt-dlp e uma origem HTTP local conferiu que baixar vídeo grava a miniatura e seu URL no manifesto. Passaram tipagem e lint, build Tauri, formatação e Clippy, três suítes Node, 51 testes Python e 14 testes Rust no Fedora 44. [Testes de obtenção](../../../tools/material-extraction/tests/test_materials.py)

### Formatação da exportação, prévia e progresso

- Na gravação das imagens, conferi os quadros de 13:21,300 e 13:26,950 em um MP4 novo. As aspas aparecem como no VTT, e o texto fica na parte inferior da imagem, com fundo escuro. O corte de 8 s também reportou avanço durante a codificação, incluindo 17%, 45% e 74% antes da finalização.
- O teste com FFmpeg confirmou que aspas, `&` e texto semelhante a uma tag passam pelo decodificador como texto literal. Os quadros sintéticos confirmaram a posição sobre a imagem, as mudanças de palavra e a pausa sem legenda. A estimativa de progresso foi testada com diferentes tempos de saída. [Testes de renderização](../../../tools/material-extraction/tests/test_clips.py)
- A automação no Tauri passou na janela padrão e na de 380 px, com a rede externa isolada. Verificou a prévia 9:16 no intervalo marcado, as legendas durante a reprodução, a parada e a repetição do trecho, o retorno à gravação, o progresso visível e a exportação do MP4. Passaram tipagem e lint, build, formatação e Clippy, três suítes Node, 50 testes Python e 14 Rust. A verificação foi feita no desktop Fedora 44. [Automação no Fedora](../../../tests/clips-fedora.mjs)

### Correção da sincronização

- O VTT bruto do vídeo de Gálatas 5 da imagem gerou 9.324 estados de exibição a partir de 2.419 blocos. Aos 5,000 s aparece o texto até “tá lá”, como na referência. “Gálatas” entra aos 6,120 s, a marca da faixa local.
- A suíte de cortes verificou o instante de cada palavra, a saída da mais antiga ao passar de 15, a transição de 10 ms presente na fonte, a preservação de faixas por bloco e a progressão em quadros decodificados do MP4. [Testes de renderização](../../../tools/material-extraction/tests/test_clips.py)
- Um corte de 4,250 a 6,750 s do vídeo da imagem foi exportado em pasta temporária. O FFprobe confirmou 2,5 s de duração, vídeo H.264 de 720 × 1280 e áudio AAC. Tipagem, lint, build Tauri, suítes Node, 48 testes Python e 14 testes Rust passaram no Fedora 44.
- A automação do executável Tauri passou com a rede externa isolada. Verificou a legenda ativa antes e depois de uma marca interna e após voltar no vídeo, além da seleção de pasta, da reprodução durante a edição e da exportação. Os saltos são concluídos antes de iniciar a reprodução de teste, para que o tempo de espera da automação não deixe o vídeo de teste chegar ao fim. [Automação no Fedora](../../../tests/clips-fedora.mjs)

### Entrega inicial

- O teste no Tauri abriu o seletor de pasta GTK, carregou vídeo, áudio e VTT, marcou o intervalo durante a reprodução e recolheu e reabriu a edição. O vídeo avançou durante a exportação. O arquivo resultante foi identificado pelo FFprobe como MP4 com H.264 e AAC. Uma segunda pasta continha somente áudio e legenda. O fluxo de reprodução e exportação rodou com rede externa isolada em janela de 1100 px com edição lateral e em janela de 380 px com edição abaixo do player. A regressão do leitor BLIVRE também passou offline no executável Fedora. [Automação do player](../../../tests/clips-fedora.mjs)
- A faixa automática já disponível no PC tinha 3.869 blocos. A comparação do início de cada bloco com a fonte confirmou a ordem das linhas em 3.835 intervalos de exibição. Um corte da gravação de 0,725 a 4,725 segundos resultou em quatro segundos de vídeo com áudio. A verificação trata da ordem e dos tempos fornecidos pelo YouTube.
- A suíte sintética verificou cortes que começam e terminam no meio de legendas, transições de 10 ms, repetição após silêncio, rejeição de tempos regressivos, áudio separado e cancelamento. Quadros decodificados do MP4 tinham texto nos dois intervalos legendados e fundo preto no intervalo silencioso. [Testes de renderização](../../../tools/material-extraction/tests/test_clips.py)
- Passaram tipagem, lint e build com Node 24.22.1, formatação, Clippy, 14 testes Rust, 11 testes Node e 46 testes Python de obtenção e cortes. A automação de download no Tauri verificou áudio sem vídeo com duas faixas VTT de fonte sintética. O teste do yt-dlp e FFmpeg usou uma origem HTTP local. A entrega foi exercitada no Fedora, sem novo download público do YouTube, publicação em redes sociais ou validação em Windows e Android.

## Encerramento dos cortes

O editor inclui **Antes do próximo vídeo**, com seletores independentes para transição e frase. Ambos começam em **Aleatório**. O versículo é Tiago 1:22. O sorteio fica estável entre a prévia e a exportação, e **Sortear novamente** escolhe outra combinação para as opções que continuam aleatórias.

As quatro transições disponíveis são dissolução curta, deslize lateral, linha de passagem e recolher o quadro. O encerramento acrescenta 4,8 segundos ao intervalo selecionado. A frase e o trecho bíblico aparecem inteiros desde a entrada, e o pequeno desenho superior se forma em 0,7 segundo. O áudio da gravação termina no fim do corte, seguido de silêncio na cartela.

As três frases incluem a orientação de pôr em prática o que foi aprendido. O trecho de Tiago 1:22 vem do pacote BLIVRE local. A referência fica a 24 px do texto na cartela de 720 × 1280. A cartela identifica edição e passagem. A duração é fixa nesta entrega. A prévia usa a mesma sequência de desenhos gerada pelo exportador, com composição da transição no navegador.

A conferência deste incremento passou no executável Tauri do Fedora 44, na janela padrão e na de 380 px, com a rede externa isolada. A automação confirmou que os três seletores começam aleatórios, fixou a frase sobre praticar o conhecimento e Mateus 7:24, reproduziu a prévia até a cartela e conferiu a duração ampliada do MP4. As quatro transições foram renderizadas nos testes Python, com áudio preservado até o fim do corte e silêncio durante a cartela. Um vídeo sem áudio também foi exportado com sucesso. Passaram tipagem e lint, build Tauri, formatação e Clippy, três suítes Node, 52 testes Python e 14 Rust. Windows e Android aguardam validação na plataforma.

Na revisão seguinte, o usuário fixou Tiago 1:22 como único versículo. O seletor de passagem foi retirado e o sorteio continua para frase e transição. O espaçamento da referência passou a acompanhar a altura real do texto bíblico, com 24 px de intervalo na cartela de 720 × 1280, compartilhada pela prévia e pelo MP4.

Essa correção passou nos dez testes Python de cortes, incluindo medição do espaçamento e rejeição da antiga opção de Mateus, e na automação Tauri do Fedora com prévia e exportação offline. Também passaram tipagem, lint, build Tauri, formatação, Clippy, três suítes Node e 14 testes Rust.


## Controles do player e posição da legenda

A barra dentro do player reúne reproduzir/pausar, voltar e avançar cinco segundos, timeline, volume, CC, modo só áudio e tela cheia. O ícone de fones alterna para **Só áudio com legenda** e o ícone de câmera volta ao vídeo. Os dois modos usam a mesma barra. Pastas contendo somente áudio e VTT abrem diretamente em uma superfície compacta de áudio. Quando houver várias faixas VTT, o botão **Faixas de legenda** abre a lista dentro do player.

Com o foco no player, **Espaço** pausa ou reproduz, **←** e **→** deslocam cinco segundos, e **↑** e **↓** ajustam o volume em cinco pontos percentuais. Os atalhos respeitam os campos de texto, seletores e controles de edição. Na prévia, os saltos ficam dentro do trecho selecionado.

O botão **CC** alterna a visualização da legenda no player. A tela cheia inclui a imagem, a legenda arrastável e a barra do aplicativo. Arraste a legenda sobre a gravação ou na prévia para ajustar a posição. O app usa coordenadas proporcionais à imagem e grava a posição no MP4. As marcas de tempo da fonte continuam determinando a entrada de cada palavra.

O botão **Aa**, ao lado do CC, abre **Tamanho da legenda**. **A−** e **A+** ajustam de 50% a 200%, em passos de dez pontos percentuais; **Restaurar 100%** recupera o padrão. O tamanho acompanha vídeo, modo áudio, tela cheia, prévia e MP4 exportado. O ajuste começa em 100% ao abrir outro material. A fonte fica bloqueada enquanto o corte está sendo preparado ou exportado, e não altera as frases ou o versículo da cartela final.

Em 01/12/2026, a automação do executável Tauri passou nas janelas padrão e de 380 px, com a rede externa isolada. Conferiu os atalhos de teclado, os botões de áudio e CC, a entrada e saída de tela cheia, o arraste real da legenda em tela cheia, os campos `min:seg`, a prévia completa e o MP4 exportado. Um teste de quadros decodificados confirmou a posição vertical escolhida para a legenda no arquivo final. Passaram os 11 testes Python de cortes, quatro suítes Node, 14 testes Rust, tipagem, lint, build Tauri, formatação e Clippy. Windows e Android aguardam verificação na plataforma.

### Verificação do ajuste de fonte

O incremento de fonte de 01/12/2026 passou no executável Tauri do Fedora 44 nas janelas de 1100 e 380 px, com rede externa isolada. A automação abriu Aa, aumentou e diminuiu o texto sem trocar a legenda, restaurou 100% e conferiu os mesmos controles em tela cheia. A prévia foi verificada a 110%, e o MP4 exportado usando esse ajuste. O painel permanece dentro da largura do player, inclusive quando os botões se distribuem em duas linhas. As verificações de barras e pulso de avanço que antes ficaram impedidas no GTK também passaram neste fluxo. Captura em `/tmp/tbs-caption-font-settings.png`. [Automação no Fedora](../../../tests/clips-fedora.mjs).

Os quadros decodificados de exportações a 50%, 100% e 150% confirmaram a mudança de altura dos caracteres, e valores inválidos foram rejeitados antes da renderização. Passaram os 12 testes Python de cortes, quatro suítes Node, 14 testes Rust, tipagem, lint, builds frontend e Tauri, formatação e Clippy. As verificações de 380 px são do desktop Fedora; não substituem o teste do APK no A20. [Teste de renderização da fonte](../../../tools/material-extraction/tests/test_clips.py).

### Centralização e ícone de reprodução

Na correção de 01/12/2026, foi reproduzido o encolhimento da área de mídia: com o contêiner ajustado para 1300 px, o limite de altura reduzia a largura do quadro para aproximadamente 878 px, deixando-o à esquerda da barra. A área da gravação agora tem largura explícita de 100%, e a imagem se ajusta ao centro preservando a proporção. O fundo do modo áudio preenche a largura inteira. A área arrastável da legenda acompanha a imagem por CSS, sem armazenar medidas anteriores ao redimensionamento.

O estado do botão é atualizado nos eventos de início, pausa e fim da mídia, com conferência do estado nativo nas atualizações do relógio. O encerramento animado da prévia conserva seu controle independente, pois nessa etapa a gravação já está pausada.

A regressão passou no executável Tauri do Fedora 44 nas janelas de 1100 e 380 px, com rede externa isolada e mídia sintética. O teste força uma área de 1300 px para conferir o limite de altura, verifica a largura total no modo áudio e a centralização da legenda em tela cheia. Também confere o desenho SVG e o nome do botão após cliques repetidos em reproduzir/pausar e verifica o atalho Espaço. Prévia, arraste em tela cheia e exportação MP4 continuaram passando. Passaram `npm run check`, `npm run build`, os dois builds Tauri, quatro suítes Node e os 11 testes Python de cortes. Não houve alteração nativa neste ajuste; Windows e Android não foram exercitados. [Automação](../../../tests/clips-fedora.mjs).

### Barras e feedback de avanço

Na revisão seguinte de 01/12/2026, volume e timeline passaram a usar o mesmo estilo de trilha, sem o padding e a borda herdados dos campos de formulário. O preenchimento termina sob o centro da bolinha de 18 px e considera o espaço real percorrido por ela. A timeline permite valores contínuos para não arredondar a posição visual em intervalos muito curtos. Os inputs nativos continuam recebendo cliques, arraste e teclado.

Avançar cinco segundos pelo botão, pela seta direita no player ou na timeline reinicia um pulso de 220 ms somente no SVG do ícone. Ele diminui para 82% e retorna ao tamanho original; a área clicável permanece fixa. A preferência do sistema por movimento reduzido desativa o pulso. Mover a timeline livremente não dispara essa animação.

Passaram tipagem e lint, build frontend, build Tauri e as quatro suítes Node. Uma conferência isolada dos estilos no WebKit do executável Fedora, com rede externa isolada, mostrou as barras em 0%, 50% e 100% e confirmou escala abaixo de 1 durante o pulso e retorno ao tamanho original. A captura ficou em `/tmp/tbs-player-ranges-styles.png`. Essa conferência usou inputs e SVG temporários com o CSS de produção, sem abrir um material.

A regressão integrada foi ampliada para conferir avanço por clique/teclado, escala e clique no centro das duas barras, mas não chegou ao player nesta revisão: o seletor GTK perdeu o foco antes de confirmar a pasta. Portanto, reprodução, prévia e exportação não foram revalidadas neste ajuste. O helper do seletor foi preservado; não houve alteração nativa, nem verificação em Windows ou Android. [Regressão integrada](../../../tests/clips-fedora.mjs).

## Tela cheia horizontal no Android

Na consulta de 01/12/2026, foi conferido o `Cargo.lock`: o aplicativo usa Wry 0.57.2. O `RustWebChromeClient` dessa versão chama `onCustomViewHidden()` ao receber `onShowCustomView()`. Portanto, o botão atual baseado em `requestFullscreen()` não pode ser considerado pronto para o APK. Também não há pedido de orientação horizontal no player nem projeto Android gerado em `src-tauri/gen/android`. A integração nativa e a orientação precisam ser tratadas na etapa Android. [Código da versão usada](https://github.com/tauri-apps/wry/blob/wry-v0.57.2/src/android/kotlin/RustWebChromeClient.kt), [tela cheia no Android WebView](https://developer.android.com/reference/android/webkit/WebChromeClient#onShowCustomView(android.view.View,%20android.webkit.WebChromeClient.CustomViewCallback)).

O comportamento pretendido é entrar em tela cheia horizontal ao tocar no ícone, mantendo vídeo, legenda arrastável, ajuste de fonte e controles na mesma superfície, e restaurar a apresentação anterior ao sair. O bloqueio de orientação pela API web tem disponibilidade limitada e normalmente depende de tela cheia; não basta adicionar uma rotação por CSS. [Orientação da tela](https://developer.mozilla.org/en-US/docs/Web/API/ScreenOrientation/lock).

O teste previsto para T05 é gerar e instalar o APK de desenvolvimento no Galaxy A20 por USB, com depuração habilitada, e registrar Android e Android System WebView. Com vídeo e VTT locais, verificar entrada em horizontal a partir do modo retrato, toque nos controles, fonte e arraste da legenda, rotação nos dois sentidos e saída pelo botão do player e pelo Voltar do Android. Conferir preservação da posição e do estado reproduzindo/pausado, áreas seguras e barras do sistema, inclusive com a rede externa desligada e rotação automática ativada ou desativada. Automatizar com Appium e UiAutomator2. Redimensionar a janela desktop ou usar um emulador não valida esse comportamento no aparelho.

Na sequência, o usuário escolheu um APK demonstrativo focado no player para o **Samsung M32**. SDK/NDK e automação foram preparados, e o teste passou no aparelho real com vídeo e legenda empacotados, fonte, arraste, entrada em horizontal e saída pelos dois caminhos. O host nativo pertence somente a esse demonstrador; não conclui a adaptação Android do aplicativo completo nem substitui o A20. [Resultado e limites do teste no M32](teste-player-m32.md).
