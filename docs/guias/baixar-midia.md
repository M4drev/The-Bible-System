# Baixar mídia

1. Abra **Baixar mídia**, cole links do YouTube e consulte os itens. Em playlists, selecione os vídeos desejados.
2. Escolha áudio, qualidade do vídeo e destino. **Não baixar vídeo** mantém áudio e legendas disponíveis. Consulte a estimativa antes de confirmar.
3. Acompanhe o progresso e o resultado por arquivo. O cancelamento preserva o que já foi obtido e registra a revisão parcial.
4. Abra a pasta de uma gravação em **Materiais** para assistir ou ouvir. [Player e cortes](player-e-cortes.md)

## Legendas e arquivos

O download procura faixas VTT em português do Brasil e distingue publicadas e automáticas. Quando o vídeo informa idioma original pt-BR, a fonte também pode identificar a faixa como `pt-orig` ou `pt`. Preserve o código original e a evidência de idioma. A ausência da faixa deve aparecer para o usuário.

O VTT bruto conserva os tempos da fonte. A cópia legível e o mapa são derivados. O manifesto da revisão guarda origem, título, arquivos e falhas. Quando disponível, a miniatura do vídeo acompanha o download e pode aparecer nos créditos do corte.

Para manutenção, consulte o [núcleo Python](../../tools/material-extraction/README.md), as [suítes do downloader](../engenharia/ambiente.md#verificar-uma-mudança) e a [regressão das faixas pt-orig](../engenharia/evidencias/integracao-extracao-t14.md#correção-da-transcrição-em-14112026).
