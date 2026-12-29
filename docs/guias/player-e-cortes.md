# Player local e cortes

1. Em **Materiais → Abrir pasta…**, escolha a pasta de uma gravação, inclusive uma pasta comum sem manifesto (ou clique em **Abrir trecho** em uma citação verificada da aba **Buscar pregações** para abrir a gravação indexada já posicionada no tempo citado). O player procura vídeo, áudio e legendas locais. Com somente áudio e VTT, permite ouvir acompanhando o texto.
2. Reproduza a gravação, escolha a faixa de legenda e ajuste fonte ou posição. Com foco no player, Espaço alterna reprodução e pausa. As setas horizontais deslocam cinco segundos.
3. Use **Marcar início aqui** e **Marcar fim aqui**. Os campos aceitam minutos, segundos e milissegundos. Confira o intervalo em **Prévia do corte** e ajuste texto âncora, posição da legenda e encerramento.
4. **Exportar MP4 com legenda** grava o vídeo vertical em `Cortes/` na pasta aberta. A reprodução continua durante a exportação. **Abrir pasta do corte** localiza o arquivo. Cancelar a exportação limpa a saída temporária.

## Contrato da legenda e da exportação

- Prefira o VTT bruto à cópia legível. Respeite os tempos internos das palavras quando presentes e os intervalos dos blocos nas demais faixas. O player e a exportação compartilham os tempos e a posição proporcional da legenda.
- A prévia mostra a composição 9:16. A exportação desconta o início do intervalo e produz H.264, 720 × 1280, 30 fps e AAC quando há áudio. Os créditos usam o título do manifesto e a miniatura local quando disponíveis.
- O encerramento usa Tiago 1:22, com frase e transição selecionáveis. A edição de cortes requer legenda temporizada.

Para alterações, confira os [testes do núcleo de cortes](../../tools/material-extraction/tests/test_clips.py), a [automação Tauri](../../tests/clips-fedora.mjs) e os [comandos no Fedora](../engenharia/ambiente.md#verificar-uma-mudança). A [evidência de sincronização](../engenharia/evidencias/cortes-verticais.md#correção-da-sincronização) documenta como a regressão foi identificada e conferida.
