# Teste do player no Samsung M32

> Registro da entrega e das verificações à época. Consulte o [plano atual](../../planejamento/plano.md) para o estado das tarefas.

O APK demonstrativo **Teste do player** foi compilado, instalado e exercitado no **M32 de Nathalie**, modelo **SM-M325FV**, em 01/12/2026. A automação Appium/UiAutomator2 passou no aparelho real. O recorte foi escolhido pelo usuário: player com vídeo sintético, legendas e tela cheia horizontal. Não é o APK do aplicativo completo.

## Ambiente e conteúdo

| Item | Conferência |
| --- | --- |
| Android | 13, API 33 |
| Android System WebView | com.google.android.webview 157.0.8103.50 |
| Tela | 1080 × 2400; orientação inicial retrato |
| Pacote instalado | org.thebiblesystem.playertest, versão 0.1.0, ARM64 |
| Base nativa | Tauri 2.12.5, Wry 0.57.2 |
| Automação | Appium 4.0.2, UiAutomator2 10.4.1 |
| Mídia | Um vídeo H.264 Baseline/AAC LC, 640 × 360, 30 s, 3.218.117 bytes |
| Fonte dos dados | Vídeo/áudio sintéticos gerados com FFmpeg e texto autoral de teste |

O áudio é um tom baixo, sem fala. As palavras foram temporizadas a cada 700 ms e processadas pela função de legendas do aplicativo. O teste comprova mudanças do texto pelo relógio da mídia, não a precisão de uma transcrição de voz. Não foram abertos arquivos pessoais do celular.

## Resultado funcional

A automação carregou a demonstração, saltou para 1,8 s e conferiu a legenda correspondente. Reproduziu e pausou pelos controles, alternou o modo áudio e retornou ao vídeo, ocultou e mostrou CC e aumentou a fonte de 100% para 120%, medindo a mudança no estilo efetivamente renderizado.

Ao tocar em tela cheia, o aparelho passou de retrato para horizontal e o documento manteve a imagem, a legenda e os controles no contêiner do player. Um arraste por toque de 100 px mudou a posição da legenda. A captura real foi conferida visualmente em `/tmp/tbs-m32-player-landscape.png`; a de retrato está em `/tmp/tbs-m32-player-portrait.png`.

O **Voltar do Android** encerrou a tela cheia, restaurou retrato e preservou a posição pausada, com tolerância de 100 ms. Em seguida, a automação iniciou a reprodução, entrou novamente em horizontal e saiu pelo botão do player, conferindo que a reprodução continuou. Ao terminar, o vídeo foi pausado e o APK permaneceu instalado e aberto.

O teste usa toques nativos do UiAutomator2 e lê o estado do WebView do próprio processo para as verificações. A espera padrão de dez segundos por uma interface parada foi desativada apenas na sessão de automação: vídeo em movimento mantém a acessibilidade ativa. A instalação inicial do auxiliar UiAutomator2 precisou ser concluída por ADB com `--no-streaming` e o aparelho desbloqueado. [Roteiro da automação](../../../tests/mobile-player/README.md#automação-no-aparelho-real) e [documentação do driver](https://appium.github.io/appium-uiautomator2-driver/latest/reference/settings/#waitforidletimeout).

## Implementação e limites

O demonstrador reutiliza `ClipStudio` e `PlayerControls`, com a edição de cortes desabilitada. O host nativo em Kotlin mostra a superfície de tela cheia, oculta as barras do sistema, solicita horizontal e restaura a configuração anterior ao sair. Esse host existe somente no projeto de teste. [Código e compilação](../../../tests/mobile-player/README.md).

O protocolo de assets retornou 200 a um pedido de intervalo do MP4 e expôs área de busca `0–0`. O adaptador demonstrativo carrega o pequeno vídeo como Blob local, revogado ao fechar o material, para permitir busca. Não se deve extrapolar essa solução para carregar gravações grandes inteiras na memória. O transporte e a seleção de materiais do aplicativo completo ainda precisam de adaptação Android.

Passaram `npm run check`, `npm run build`, a tipagem do demonstrador, formatação Rust dos dois projetos, compilação do APK ARM64, as quatro suítes Node e a regressão de cortes no Tauri/Fedora com rede externa isolada. A regressão desktop confirmou que a opção usada pelo demonstrador não removeu a edição, prévia ou exportação do fluxo normal. O teste móvel utilizou conteúdo empacotado, mas não alterou a conectividade global do aparelho nem mediu qualidade do alto-falante, bateria, memória ou taxa de quadros.

A abertura de gravações do celular, downloads, exportação e o restante do aplicativo não foram validados neste APK. O Galaxy A20 e Windows não foram exercitados. A T05 permanece pendente no [plano](../../planejamento/plano.md).

## Abrir novamente o APK já instalado

Com o M32 conectado por USB e o ambiente temporário desta máquina disponível:

```bash
cd "/home/matheus/Documents/Projects/The Bible System"
. src-tauri/target/android-tools/env.sh
"$ANDROID_HOME/platform-tools/adb" -P 5038 -d shell am start -n org.thebiblesystem.playertest/.MainActivity
```

No celular, também é possível abrir **Teste do player** pelo ícone. **Abrir pasta…** carrega somente a demonstração deste APK; o botão de tela cheia entra na horizontal.

O APK está em `tests/mobile-player/src-tauri/gen/android/app/build/outputs/apk/universal/debug/app-universal-debug.apk`, com **134.253.894 bytes**. É um build de depuração com dados de depuração nativa removidos, não um pacote de distribuição otimizado. SHA-256:

```text
8ddd2c37a76193720006da2b1237aac690ef17be71251fc2a2997cb6316ba0ca
```
