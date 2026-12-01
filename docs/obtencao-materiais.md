# Obtenção de materiais — T14

**Escopo vigente desde 30/11/2026.** Materiais abre uma pasta do PC para assistir a uma gravação e exportar cortes verticais legendados durante a reprodução. Baixar mídia oferece vídeo ou somente áudio, com as faixas VTT disponíveis. A categorização por IA, a consulta por JSON e os vínculos de materiais descritos no histórico saíram do aplicativo. Ver [player e cortes](cortes-verticais.md).

Entrega em 12/11/2026, antecipada por pedido explícito do usuário antes de T08/T09.
O ponto de partida foi o script `yt_mp3_gui.py` em
`/home/matheus/Documents/Projects/yt_mp3_download`, que obtinha apenas MP3.
O usuário pediu inicialmente modularização, qualidades de áudio/vídeo, todas as faixas VTT,
múltiplos links, seleção de playlists e destino escolhido com uma pasta por vídeo.
Autorizou materiais descartáveis para verificação, com remoção após os testes.

## Atualização de 13/11/2026

A obtenção agora integra a aba **Extrair materiais** no Tauri, por solicitação
expressa do usuário, com downloads VTT limitados a `pt-BR`. A lógica de mídia,
playlists, revisões, manifestos, cópia legível, espera e HTTP 429 foi preservada.
O restante deste documento registra a entrega original. O guia atual e as
verificações estão em [integração da T14](integracao-extracao-t14.md).

## Entrega e localização

A fonte versionável está em [tools/material-extraction](../tools/material-extraction/README.md).
O caminho `/home/matheus/Documents/Projects/material-extraction` é um link simbólico
para essa pasta: ambos abrem exatamente o mesmo código, sem cópias divergentes.
O diretório anterior foi preservado como cópia de segurança temporária em
`/tmp/yt-mp3-original-9ggbe53_/yt_mp3_download`; não é backup permanente.
A entrada `yt_mp3_gui.py` continua disponível na nova pasta.

O núcleo separa domínio, serviço de obtenção, adaptador yt-dlp, subprocessos,
armazenamento, configuração e interface Tkinter. Os adaptadores de obtenção e
WebVTT usam yt-dlp; somente a interface conhece Tk. A consulta de metadados e os downloads não
executam na thread da interface. O cancelamento encerra o processo de obtenção
e seus subprocessos, incluindo FFmpeg, em vez de esperar pelo próximo vídeo.
Os trabalhos em segundo plano recebem somente dados, serviços e fila de eventos,
sem referências à janela ou a variáveis Tk. A consulta da fila fica ativa apenas
enquanto há uma operação em andamento.

Recorte implementado:

- Áudio original sem reconversão ou MP3 de 64/128/192/256/320 kbps, incluindo
  extração quando a fonte disponível contém áudio e vídeo juntos.
- Vídeo opcional com teto de 360/480/720/1080p ou melhor disponível, com áudio;
  união de faixas em MKV sem transcodificação dos codecs.
- VTT somente em português, espanhol e inglês, incluindo variantes regionais e
  de origem, conforme o ajuste posterior ao teste manual. Faixas anunciadas em
  `subtitles` e `automatic_captions` ficam em caminhos
  separados, incluindo o mesmo idioma nas duas origens. Escolhe VTT nativo ou
  converte explicitamente outro formato. Não faz ASR local nem inventa faixas.
- Lote de links e popup por playlist, inicialmente com todos os itens selecionados;
  seleção/deseleção, ordem da playlist e deduplicação dos vídeos no mesmo lote.
- Consulta anterior à obtenção com formatos, número de faixas, estimativas,
  diferença de espaço do vídeo e espaço livre. Tamanhos desconhecidos e custo
  temporário são explícitos. Não promete um limite máximo de uso de disco.
- Pasta estável `youtube-<id>` sob o destino escolhido; cada execução cria sua
  própria revisão com manifesto v1, mídias e transcrições. Reexecução baixa uma
  nova revisão e preserva a anterior, sem usar o histórico global de MP3 antigos.
- Identidade estável do material/faixa, identificação dos arquivos por SHA-256,
  caminhos relativos, fonte, idioma, natureza conhecida, opções, formatos,
  estado completo/parcial/falha/cancelamento e erros. Metadados ausentes ficam nulos.
- Espera cancelável de 5 s antes de cada VTT e interrupção do lote no primeiro
  HTTP 429, sem repetir a legenda nem continuar com outros arquivos/vídeos.
  Arquivos já concluídos são preservados; `not_attempted` registra caminhos
  restantes no manifesto, e o resumo informa vídeos que não chegaram a iniciar.

O usuário relatou 429 na primeira faixa automática `ab`, seguida de outra tentativa
em `aa`, no vídeo `3RCNEcRH89o`. A configuração anterior solicitava todos os idiomas
e continuava após esse erro; o usuário então escolheu restringir a PT/ES/EN.
O filtro é aplicado na consulta e novamente antes da obtenção de um plano já
preparado. O manifesto registra `transcript_language_policy` com `pt`, `es` e `en`.
Os idiomas fora desse recorte não geram solicitações de arquivos.

## Preparação de VTT para leitura

O usuário comparou `docs/others/3RCNEcRH89o.vtt` com a faixa automática `content.pt.vtt`
obtida em `20261112T220041Z-cd028eb22438`. A referência tem 1.935 cues; a fonte obtida
tem 3.869 cues, marcações por palavra e linhas progressivas, incluindo transições
de 10 ms. A [especificação WebVTT](https://www.w3.org/TR/webvtt1/#webvtt-cue-text)
permite timestamps internos, classes e ajustes de apresentação. A inspeção do
`FFmpegSubtitlesConvertorPP.run` da versão instalada confirma que VTT → VTT conserva
o arquivo; converter de contêiner não normaliza essas repetições de exibição.
O problema é inadequação do bruto para leitura direta, não corrupção dessa fonte.

O módulo `readable_vtt.py` usa o parser da dependência já instalada e acrescenta
uma cópia de leitura. Remove marcações visuais, agrega linhas idênticas que
permanecem em cues consecutivos no padrão progressivo e preserva novas ocorrências
com tempos por palavra. Transições curtas de até 20 ms podem continuar a mesma
exibição; frases não são removidas por terem aparecido anteriormente no material.
Cues simples sem esse padrão não são deduplicados. Repetições legítimas foram
incluídas nos testes. Sobreposições temporais válidas permanecem permitidas.

Cada faixa nova passa a ter o bruto `.vtt`, o `.readable.vtt` e um `.readable.json`
com transformação v1, hashes e índices dos cues originais para cada trecho derivado.
O manifesto distingue as duas representações da mesma faixa e registra o mapa
como `transcript_provenance`. Se a derivação falhar, o bruto já obtido permanece
registrado e a extração fica parcial. Nenhum texto é corrigido por IA; nomes,
referências e palavras transcritas não são reinterpretados. O original conserva
também os tempos por palavra e toda a marcação removida da cópia de leitura.

O botão **Preparar VTT local…** e o comando `python3 -m material_extraction.readable_vtt`
permitem gerar a cópia de um arquivo existente, sem rede e sem reescrever o original
ou o manifesto anterior. Saídas existentes também são recusadas. Para o vídeo do
usuário, as duas faixas locais `pt` e `pt-orig` receberam cópias ao lado das fontes,
sem nova obtenção. Ambas produziram 1.935 trechos, com texto idêntico aos 1.935 cues
da referência, na mesma ordem. Os intervalos seguem a fonte bruta: o primeiro termina
em 3.350 ms, enquanto a referência termina em 3.360 ms. Não foi feito realinhamento
de áudio nem copiados os tempos da referência.

Os hashes das duas fontes e do manifesto anterior foram conferidos antes/depois e
permaneceram iguais. SHA-256 da fonte: `ecd145e9ca53e03a6121adf577c871067bfb5e245ec07f7f2137e6ae9cbdf1f8`;
da cópia legível: `6bdb9697d9c9ad35d4a70476c1ef4cb840735262dbc6b04d7dc5c5612bc4f131`.
Essas saídas locais são a correção solicitada dos arquivos do usuário, não acervo
distribuído. Os testes sintéticos continuam usando diretórios descartáveis.
O ajuste não escolhe a fonte canônica da T08 nem modifica seus seletores futuros.

Este manifesto registra a preparação. Não substitui o contrato de importação da T10
nem realiza categorização, atribuição de professores/falantes ou análise bíblica.
Canal/publicador não é convertido em professor. A licença anunciada é preservada,
e permissão de redistribuição continua `not_verified`. Os materiais de teste não
foram incorporados ao acervo nem ao Git.

## Verificações

Ambiente: Fedora 44 KDE, Python 3.14.6, Tk 9.0, yt-dlp 2026.08.19,
FFmpeg/ffprobe 8.1.2 e Deno 2.9.7. A dependência direta do yt-dlp foi fixada na
versão disponível/testada. O extra `default` é a forma documentada de instalar EJS.
Fontes primárias consultadas: [yt-dlp](https://github.com/yt-dlp/yt-dlp#readme) e
[EJS](https://github.com/yt-dlp/yt-dlp/wiki/EJS).

| Verificação | Evidência |
| --- | --- |
| `python3 -B -m unittest discover -s tests -v` na pasta da ferramenta | 31 testes aprovados, sem testes ignorados no Fedora. Cobrem links, escolhas inválidas, estimativas, tradução/ASR, filtro PT/ES/EN com variantes, exclusão de outros idiomas em planos preparados, arquivos publicados/automáticos no mesmo idioma, hashes, revisões anteriores, falhas parciais, ausência de legendas, cancelamento, normalização progressiva, repetições legítimas, entidades, mapa temporal e proteção contra sobrescrita. |
| Tk real | Testes abrem os controles Tk, conferem seleção inicial de todos os itens da playlist, respeitam a seleção ajustada, cancelam o diálogo e verificam que a confirmação mostra espaço antes de iniciar o download. O fluxo assíncrono completo, desde a consulta até o resumo e os arquivos no destino, também foi exercitado com dados sintéticos. Não houve automação por navegador. |
| yt-dlp e FFmpeg reais com fixtures locais | Servidor HTTP em loopback fornece MP4 de um segundo e VTT autorais/sintéticos. Obtenção real de MP3, vídeo e duas faixas VTT; ffprobe confirma MP3. A reexecução preserva os bytes anteriores. Diretórios temporários são removidos pela suíte. |
| Cancelamento de I/O | Servidor local com resposta atrasada; cancelamento encerra o subprocesso em menos de 2,5 s. O manifesto de revisão interrompida é coberto por teste de comportamento. |
| `python3 -m compileall -q material_extraction yt_mp3_gui.py` | Compilação Python aprovada no caminho final. |
| Build wheel | Gerado `material_extraction-0.1.0-py3-none-any.whl` com ambiente temporário e setuptools 84.2.1. Não altera o Python do sistema. |
| YouTube real — vídeo `jNQXAC9IVRw` (19 s) | MP3 a 128 kbps (304.941 bytes), vídeo até 360p, obtido em 240p (474.564 bytes), e duas faixas VTT (440/339 bytes) obtidos sem falhas. |
| YouTube real — primeira entrega, antes do filtro de idiomas | Duas extrações completas de áudio original (247.111 bytes cada) e quatro faixas VTT: `en` e `de`, publicadas e automáticas, em caminhos distintos. Natureza das automáticas retornou sem indicação suficiente: registrada como `unknown`, sem inferir ASR ou tradução. Dois manifestos/revisões preservados. Após o ajuste, `de` é excluído. |
| HTTP 429 simulado | Servidor local devolve 429 para uma faixa VTT. O adaptador informa erro tipado, com exatamente uma solicitação e nenhuma repetição. Testes de comportamento preservam áudio já concluído, registram VTT sem tentativa e impedem iniciar o próximo vídeo; 429 na preparação também interrompe as consultas. |
| Espera antes do VTT | Cancelar durante a espera de 5 s termina em menos de 2,5 s e não chega a solicitar a faixa ao servidor local. Não foram feitas novas solicitações ao YouTube durante o ajuste do 429. |
| VTT de leitura e Tk | A obtenção local sintética registra bruto, derivado e mapa; botão de preparação local gera ambos os derivados sem chamar o adaptador de download. A referência real foi comparada por todos os 1.935 textos e os intervalos derivados foram validados. Compilação Python, wheel, `npm run check`, `npm run build` e revisão de links/diff repetidos. |
| YouTube real — playlist | A playlist de teste do yt-dlp `PLt5yu3-wZAlSLRHmI1qNm0wjyVNWw1pCU` foi listada com um vídeo. A seleção múltipla/deseleção foi conferida com playlist sintética de dois vídeos nos controles Tk. |
| Falha real | O antigo vídeo de teste `BaW_jenozKc` retornou indisponível. A ferramenta reportou erro de obtenção, sem sucesso falso. |
| Limpeza | Mídias, VTT e manifestos dos testes reais/sintéticos foram obtidos somente em diretórios temporários e apagados ao terminar, inclusive na reexecução. As cópias legíveis dos VTT que o usuário já havia baixado foram preservadas para sua conferência. Não há acervo de teste distribuído. |
| Verificações do repositório | `npm run check` e `npm run build` aprovados. Links locais, coerência do escopo/plano e `git diff --check` revisados. |

Para reproduzir o build wheel em um ambiente sem setuptools:

```sh
python3 -m venv --system-site-packages /tmp/material-extraction-venv
/tmp/material-extraction-venv/bin/python -m pip install 'setuptools>=77'
cd "/home/matheus/Documents/Projects/material-extraction"
/tmp/material-extraction-venv/bin/python -m pip wheel --no-deps --no-build-isolation \
  --no-cache-dir --wheel-dir /tmp/material-extraction-wheel .
```

O primeiro build falhou pela ausência de setuptools; foi corrigido com o ambiente
temporário acima e repetido com sucesso. O sandbox restringe sockets locais e
display; os testes de integração/interface foram executados fora dessa restrição.
Uma execução ampliada da suíte encontrou coleta de objetos Tcl pela thread de I/O
após os testes de interface. Foram removidas as referências à janela nos trabalhos
em segundo plano, e o encerramento dos testes passou a coletar os widgets na thread
principal. A suíte dessa correção passou com 16 testes, sem avisos de Tcl nem testes
ignorados. As fixtures da execução interrompida também foram identificadas e removidas.
O yt-dlp emitiu aviso de impersonação não disponível durante a obtenção real,
sem impedir os downloads. Não foi instalada dependência adicional para esse aviso.

Windows, APK/A20, instalador e integração com o leitor não foram testados nesta
tarefa. Não houve alteração nativa Rust/Tauri; suas verificações não se aplicam
à ferramenta Python. As duas qualidades MP3 exercitadas foram 128 e 192 kbps;
as demais usam a mesma opção do FFmpeg e ficam disponíveis para teste manual.
Conteúdos restritos podem falhar; autenticação/cookies não foi implementada.
O YouTube pode limitar requisições mesmo com três idiomas. Esperar 5 s e reduzir
faixas não garante desbloqueio imediato. Em 429, aguardar antes de uma nova execução;
não há prazo de liberação garantido. A semântica do erro e as opções de espera
foram conferidas na [FAQ](https://github.com/yt-dlp/yt-dlp/wiki/FAQ#http-error-429-too-many-requests-or-402-payment-required)
e nas [opções oficiais](https://github.com/yt-dlp/yt-dlp#workarounds).

## Teste manual

As dependências necessárias já estão disponíveis neste Fedora:

```sh
cd "/home/matheus/Documents/Projects/material-extraction"
python3 -m material_extraction
```

Cole links, escolha áudio e vídeo, mantenha VTT marcado, selecione o destino e
clique em **Consultar e preparar download**. Ajuste a seleção da playlist, confira
os tamanhos e clique em **Baixar materiais**. Confira o resumo, as pastas e os
manifestos; repetir o lote cria outra revisão sem modificar a anterior.
Abra `*.readable.vtt` para a conferência do texto; `*.vtt` sem esse sufixo é a
fonte preservada. Para um arquivo já baixado, use **Preparar VTT local…** em vez de
iniciar outro download; confira a cópia e o JSON de proveniência no destino escolhido.
O [guia da ferramenta](../tools/material-extraction/README.md) detalha a instalação
em outro ambiente e o significado de arquivos parciais. O usuário fará a conferência
manual com seus próprios links. Commit/push da T14 autorizados explicitamente pelo usuário em 12/11/2026,
conforme [AGENTS.md](../AGENTS.md).
