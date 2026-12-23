# APK de teste do player

Recorte escolhido pelo usuário em 01/12/2026 para o Samsung **M32 de Nathalie**. O APK se chama **Teste do player**, com pacote `org.thebiblesystem.playertest`, separado do aplicativo completo.

Usa `ClipStudio` e `PlayerControls` do aplicativo. A opção `allowClips={false}` retira a edição e a exportação desta demonstração. O adaptador de teste abre um vídeo sintético empacotado e suas legendas, sem ler pastas ou arquivos pessoais do celular. **Abrir pasta…** carrega essa demonstração; não abre um seletor Android neste recorte.

O vídeo H.264/AAC de 30 segundos é gerado localmente com o FFmpeg, usando `testsrc2` e um tom baixo de áudio. O texto foi escrito para este teste, com entradas a cada 700 ms, processadas pela mesma função `caption_windows` do aplicativo. Não há fala humana no áudio; o teste verifica o relógio de exibição, não a precisão de uma transcrição de voz.

O vídeo pequeno desta demonstração é carregado como Blob local, revogado ao fechar o material. No Android testado, o protocolo de assets respondeu 200 a um pedido de intervalo e informou área de busca `0–0`; usar o arquivo diretamente impedia saltos. O aplicativo completo usa outro transporte de mídia, que ainda precisa de adaptação e validação no Android.

`android/MainActivity.kt` é o host nativo específico deste APK. Ele recebe o pedido de tela cheia, mostra a superfície do WebView, oculta as barras do sistema, solicita horizontal e restaura a apresentação anterior ao sair. O Voltar do Android também encerra a tela cheia. Esse cliente não foi integrado ao aplicativo principal e não substitui a adaptação Android dos demais recursos do Wry, da seleção de arquivos ou do exportador.

## Preparação e compilação nesta máquina

Os comandos abaixo pressupõem a cópia de trabalho que contém o código do demonstrador. Esta entrega documental inclui o roteiro e as evidências do teste.

O ambiente local está registrado em [preparação do Android](../../docs/engenharia/evidencias/preparacao-ambiente.md#conexão-usb-com-o-samsung-m32). O SDK, JDK e as ferramentas ficam na pasta ignorada `src-tauri/target/android-tools/`; `/tmp/tbs-android-tools` aponta para ela. As chaves de depuração e o servidor ADB usam a preparação temporária em `/tmp/tbs-android/`, porta 5038.

```bash
cd "/home/matheus/Documents/Projects/The Bible System"
. src-tauri/target/android-tools/env.sh
cd tests/mobile-player
cargo tauri android init --ci --skip-targets-install
cargo tauri android build --debug --apk --target aarch64 --ci
```

O hook de build gera a mídia de teste, verifica os tipos, compila a interface e copia a Activity versionada para o projeto Android gerado. `Cargo.lock` fixa Wry 0.57.2, a versão usada pelo aplicativo principal. As dependências React/TypeScript/Vite vêm do manifesto e lockfile da raiz. Nenhuma instalação npm adicional é necessária nesta pasta.

O APK fica em `src-tauri/gen/android/app/build/outputs/apk/universal/debug/app-universal-debug.apk`. Apesar do nome `universal`, este comando compila somente ARM64. O build é de depuração, com inspeção do WebView habilitada e dados de depuração nativa removidos para reduzir o tamanho; não é um pacote de distribuição otimizado.

## Instalar e abrir no aparelho USB autorizado

Com um único celular USB conectado e a depuração autorizada:

```bash
cd "/home/matheus/Documents/Projects/The Bible System"
. src-tauri/target/android-tools/env.sh
"$ANDROID_HOME/platform-tools/adb" -P 5038 -d install -r -t --no-streaming tests/mobile-player/src-tauri/gen/android/app/build/outputs/apk/universal/debug/app-universal-debug.apk
"$ANDROID_HOME/platform-tools/adb" -P 5038 -d shell am start -n org.thebiblesystem.playertest/.MainActivity
```

## Automação no aparelho real

`android-test.mjs` inicia um Appium local e usa UiAutomator2 para os toques e o Voltar do Android. Uma conexão DevTools ao processo do próprio APK permite conferir o relógio da mídia, os estilos e o estado de tela cheia. Não usa ChromeDriver nem lê conteúdo de outros aplicativos. O script exige `TBS_ANDROID_SERIAL` para identificar explicitamente o aparelho autorizado.

Com Appium/UiAutomator2 preparados no ambiente local, executar da raiz:

```bash
. src-tauri/target/android-tools/env.sh
export TBS_ANDROID_SERIAL=SERIAL_DO_APARELHO_AUTORIZADO
node tests/mobile-player/android-test.mjs
```

O Appium pode instalar seus auxiliares `io.appium.settings` e `io.appium.uiautomator2.server`, além da instrumentação `.test`. Manter o aparelho desbloqueado durante a preparação e o teste. Os logs ficam em `/tmp/tbs-android/mobile-player-appium.log`; as capturas, quando o fluxo alcançar essas etapas, em `/tmp/tbs-m32-player-portrait.png` e `/tmp/tbs-m32-player-landscape.png`.

Este recorte não valida o aplicativo completo, importação de gravações do celular, exportação, downloads ou o desempenho mínimo no Galaxy A20. A T05 permanece pendente no [plano](../../docs/planejamento/plano.md).

O fluxo Appium passou no M32 real em 01/12/2026. [Resultados, capturas e limites](../../docs/engenharia/evidencias/teste-player-m32.md).
