# Preparação do ambiente

> Registro da entrega e das verificações à época. Consulte o [plano atual](../../planejamento/plano.md) para o estado das tarefas.

Data: 10/11/2026. Incremento autorizado: instalar dependências, gerar lockfiles e
verificar o esqueleto existente, sem iniciar funcionalidades ou baixar acervos.

## Ambiente e critérios

Fedora 44 KDE, x86_64; Node 24.18.0 e npm 11.16.0 já estavam instalados.
Rust 1.99.1 e Cargo 1.99.1 preparados via rustup no usuário, com rustfmt e Clippy.
O instalador foi executado com perfil mínimo e sem modificar os arquivos do shell;
usar `. "$HOME/.cargo/env"` para incluir as ferramentas no PATH do terminal atual.

Critérios deste incremento: instalação reprodutível por lockfiles, tipagem/lint e
build do frontend aprovados, preparação da CLI Tauri 2, verificações do Rust e build
nativo do esqueleto no Fedora. Registrar separadamente a inspeção de execução; não
confundir o esqueleto estático com a implementação/teste do leitor offline.

## Pacotes nativos do Fedora

Instalação realizada pelo usuário com sudo. Os comandos abaixo são separados por
necessidade operacional, não por etapa do produto. Copiar cada comando inteiro:

```sh
sudo dnf install gcc gcc-c++ make webkit2gtk4.1-devel openssl-devel curl
sudo dnf install wget file libappindicator-gtk3-devel librsvg2-devel libxdo-devel
```

Os timeouts de mirrors no primeiro download foram recuperados; a transação terminou
com `Complete!`. Uma quebra de linha antes de `wget` fez o shell executar o programa
separadamente, tentando resolver os nomes dos pacotes como endereços. A segunda
instalação corrigiu os pacotes restantes. O executável `wget` é fornecido pelo pacote
`wget2-wget` neste ambiente; `rpm -q wget` sozinho não detecta esse provedor.

Confirmados via pkg-config: GTK 3.24.52, WebKitGTK 2.54.2, OpenSSL 3.5.9,
AppIndicator 12.10.0, librsvg 2.62.4 e libxdo 3.20211022.1.

Fonte dos pré-requisitos: [documentação oficial do Tauri](https://v2.tauri.app/start/prerequisites/).

## Dependências e reprodução

- Frontend: `npm install --no-fund` gerou `package-lock.json`; reinstalações usam `npm ci`.
- Rust: a resolução de `src-tauri/Cargo.toml` gerou `src-tauri/Cargo.lock`; usar `--locked`
  nas verificações para impedir alterações involuntárias da resolução.
- CLI Cargo do Tauri **2.12.4**, instalada no usuário. A instalação inicial resolveu
  a faixa `^2.0.0`; para reproduzir a mesma versão:
  `cargo install tauri-cli --version 2.12.4 --locked -j 2`.
- ESLint atualizado de 9.39.4 (instalação avisava fim de suporte) para 10.14.0,
  `@eslint/js` para 10.0.1 e `typescript-eslint` para 8.72.2, compatíveis pelos peers.
- Override `minimatch: 11.0.1` corrige a dependência de lint afetada por
  [GHSA-g3hv-75wg-m249](https://github.com/advisories/GHSA-g3hv-75wg-m249).
  É uma substituição de versão principal transitiva; verificar o lint após reinstalar
  e reavaliar o override quando as dependências adotarem uma versão corrigida.

A CLI Cargo segue o caminho já definido no projeto; não foi adicionada a CLI npm.
[Referência oficial da CLI](https://v2.tauri.app/reference/cli/).

## Resultados e limites

| Verificação | Resultado |
| --- | --- |
| `npm ci --no-fund` | Aprovada: instalação reproduzida a partir do lockfile. |
| `npm run check` | Aprovada: TypeScript e ESLint sem avisos. |
| `npm run build` | Aprovada: frontend gerado em `dist/`. |
| `npm audit` | Zero vulnerabilidades reportadas na consulta desta data. |
| `cargo fmt --manifest-path src-tauri/Cargo.toml -- --check` | Aprovada. |
| `cargo check --manifest-path src-tauri/Cargo.toml -j 2` | Aprovada; primeira resolução gerou Cargo.lock. |
| `cargo clippy --manifest-path src-tauri/Cargo.toml --locked -j 2 -- -D warnings` | Aprovada. |
| `cargo build --manifest-path src-tauri/Cargo.toml --locked --features tauri/custom-protocol -j 2` | Aprovada: executável nativo debug com frontend empacotado. |
| Abertura do executável no Fedora 44 | Aprovada: AT-SPI confirmou “Sua Bíblia” e “Nenhuma edição disponível” na janela do processo iniciado; aplicativo fechado após a inspeção. |
| `npm run desktop:build -- --debug --no-bundle -- --locked -j 2` | Aprovada com CLI 2.12.4: gerou o executável debug sem instalador. |
| Revisão documental | Coerência, links locais e `git diff --check` revisados. |

O executável usado foi `src-tauri/target/debug/the-bible-system`, sem servidor Vite.
A inspeção AT-SPI foi pontual, por script temporário, restrita ao processo iniciado;
confirma abertura e renderização do esqueleto, sem criar uma suíte do componente estático.
Não houve teste de fluxo do leitor ou de operação com acervo (volume: zero).

Nenhuma funcionalidade foi implementada e os fontes do aplicativo foram preservados.
Não há suíte de comportamento: ainda não existem leitor, banco conectado,
importadores ou acervo. Não executar uma suíte vazia como evidência funcional.

O `desktop:build` emitiu um aviso: o identificador provisório
`org.thebiblesystem.app` termina em `.app`, extensão usada por bundles macOS.
O aviso não impediu o build Linux. Rever a identidade na etapa de distribuição;
não foi escolhido outro identificador nesta preparação.

SDK/NDK Android, APK/A20, Windows, instaladores, desempenho e operação com acervo
permanecem fora desta verificação. O design documentado não foi aplicado à interface.

## Revisão do núcleo — 11/11/2026

O plano foi simplificado para consulta de materiais. A base executável mantém
somente BLIVRE e o schema 3 retira edições em rascunho de instalações anteriores.
A migração preserva preferências e sinaliza passagem removida, sem remapeá-la.
Os resultados desta revisão estão em [decisões de escopo](../../historico/decisoes-de-escopo.md);
os resultados anteriores deste arquivo são registros históricos.

O Node padrão do terminal era 24.18.0. Para as verificações finais, foi preparado
Node 24.22.1 em `/tmp/tbs-core-node/node-v24.22.1-linux-x64/bin`, com SHA-256 conferido
no `SHASUMS256.txt` oficial. Cargo e tauri-driver vieram de `$HOME/.cargo/bin`,
e o WebKitWebDriver manteve o caminho local documentado na T03. A automação offline
precisou executar fora do sandbox da sessão para criar o namespace de rede.
Não houve alteração de dependências do aplicativo nem preparação do ambiente Android.

## Preparação da T09 — 13/11/2026

O terminal iniciou com Node 24.18.0. Foi obtido Node 24.22.1 de nodejs.org,
conferido o SHA-256 de `SHASUMS256.txt` e extraído em
`/tmp/tbs-node24/node-v24.22.1-linux-x64`. As verificações finais usam esse PATH;
nenhuma configuração global de Node foi alterada. O diretório é temporário.

O transporte de mídia exige `tiny_http = 0.12.0`, `http-range = 0.1.6` e
`getrandom = 0.4.3`, fixados no manifesto Rust e lockfile. A obtenção inicial
precisou de rede; a reprodução usa somente o loopback local. O experimento
`asset://` falhou no WebKitGTK e foi substituído; ver o
[registro da T09](../../historico/consulta-materiais-t09.md) e a
[pesquisa de integração](../../historico/pesquisas/pesquisa-consulta-materiais.md).

ffmpeg/ffprobe e NumPy 2.4.6 já estavam disponíveis e foram usados para a
conferência separada de mídias. Nenhum modelo de reconhecimento de fala foi
instalado. A conferência de palavras versus VTT permanece distinta da correlação
de áudio/vídeo. Os recursos de preparação não são dependências do leitor offline.


## Área de estudo da T09 — 13/11/2026

A operação de intuitividade não adiciona dependências npm. A persistência da
disposição usa preferências locais validadas; conteúdos continuam no SQLite e
as mídias nos arquivos conferidos. O transporte admite até oito sessões de
mídia para os painéis, mantendo os limites de requisições por sessão.
O build de teste estreito usa `tests/tauri-narrow.conf.json` e é copiado para
`/tmp/tbs-t09-narrow`; o executável padrão é recompilado com a janela normal.
Resultados, comandos e limites em [operação de intuitividade](../../historico/operacao-intuitividade-t09.md).


## Remoção de Assuntos — 13/11/2026

Nenhuma dependência nova foi instalada. O contrato de categorização e consulta
passa a v2; o schema SQLite a 5. A automação agora pode criar dados autorais em
`/tmp`, com os codecs ffmpeg já disponíveis, sem depender do piloto apagado.
Ver [simplificação e verificações](../../historico/simplificacao-assuntos.md).

## Conexão USB com o Samsung M32

Em 01/12/2026, o usuário solicitou antecipar o teste no **M32 de Nathalie** e ativou as opções do desenvolvedor e a depuração USB. O ADB confirmou o estado `device`, com autorização de depuração aceita no aparelho. A leitura de metadados confirmou:

| Campo | Resultado |
| --- | --- |
| Modelo | Samsung SM-M325FV |
| Nome do dispositivo | M32 de Nathalie |
| Android | 13, API 33 |
| Arquiteturas | arm64-v8a, armeabi-v7a, armeabi |
| Android System WebView | com.google.android.webview 157.0.8103.50 |
| Resolução física | 1080 × 2400 |

O ADB não estava no PATH. As [Android Platform-Tools oficiais](https://developer.android.com/tools/releases/platform-tools) foram baixadas de `https://dl.google.com/android/repository/platform-tools-latest-linux.zip` para `/tmp/tbs-android/` e extraídas nessa pasta. A versão executada é ADB 1.0.41, Platform-Tools 37.0.3-16887417. Não houve instalação global.

Foi gerada uma chave de teste em `/tmp/tbs-android/user/adbkey`, e o servidor foi iniciado na porta local **5038**, com conexão automática por mDNS desativada. Para conferir novamente enquanto essa preparação temporária existir:

```bash
ANDROID_USER_HOME=/tmp/tbs-android/user \
ADB_VENDOR_KEYS=/tmp/tbs-android/user/adbkey \
ADB_MDNS_AUTO_CONNECT=0 \
/tmp/tbs-android/platform-tools/adb -P 5038 devices -l
```

As leituras no aparelho se limitaram a modelo, nome, Android/API, arquiteturas, pacote WebView e resolução. O volume MTP não foi usado para abrir arquivos pessoais. O acesso USB e os sockets do ADB exigiram execução fora do sandbox da sessão; `lsusb` dentro dele falhou ao inicializar libusb.

Na primeira conferência, foi verificada somente a conexão de desenvolvimento. Em seguida, o usuário escolheu um APK separado para testar o player com mídia demonstrativa, em vez de antecipar a adaptação completa dos materiais. Os resultados no M32 são adicionais e não substituem a futura validação no Galaxy A20. [Etapa móvel T05](../../planejamento/plano.md).

## Preparação do APK demonstrativo do player

Para o recorte escolhido, foram preparados JDK Eclipse Temurin `21.0.13.1+2`, SDK Platforms `37.0` e `36`, Build-Tools `37.0.0` e `36.0.0`, Platform-Tools `37.0.3` e NDK `29.0.14206865`. O alvo `aarch64-linux-android` foi adicionado ao Rust 1.99.1 existente. As Command-line Tools `15859902` tiveram o SHA-256 conferido contra a página do Google; o JDK teve o SHA-256 conferido contra os metadados oficiais da Adoptium. Os dados públicos de origem do JDK estão em `src-tauri/target/android-tools/jdk-source.json`.

As ferramentas e o cache Gradle ficam em `src-tauri/target/android-tools/`, já ignorado pelo Git, com um atalho `/tmp/tbs-android-tools` para evitar espaços nos caminhos das ferramentas. O arquivo local `env.sh` dessa pasta configura `JAVA_HOME`, `ANDROID_HOME`, `NDK_HOME`, `GRADLE_USER_HOME`, Node 24.22.1 e a conexão ADB na porta 5038. Não foi alterado o Java padrão do sistema. O Gradle 9.6.1 e o Android Gradle Plugin 9.3.1 vêm do projeto gerado pela CLI Tauri 2.12.4.

Appium `4.0.2` e UiAutomator2 `10.4.1` foram instalados localmente nessa pasta de ferramentas; `APPIUM_HOME` é `/tmp/tbs-android-tools/appium-home`. Os auxiliares Android são os do driver oficial. O servidor UiAutomator2 `11.6.1` excedeu o prazo inicial de instalação enquanto a tela estava em repouso. Com o M32 desbloqueado, sua instalação direta por ADB com `--no-streaming` foi concluída. A automação mantém os toques limitados ao pacote do APK de teste.

O projeto separado está em [tests/mobile-player](../../../tests/mobile-player/README.md), com Tauri 2.12.5 e Wry 0.57.2, esta última fixada no lockfile para acompanhar a versão do aplicativo principal. O APK `org.thebiblesystem.playertest` foi compilado para ARM64 e instalado no M32. O host nativo de tela cheia é exclusivo da demonstração. O aplicativo completo e sua abertura de pastas não foram substituídos por esse adaptador de teste.

O primeiro carregamento direto do MP4 empacotado revelou um limite do protocolo de assets no aparelho: o pedido `Range: bytes=0-31` recebeu 200, sem `Content-Range`, e a mídia informou área de busca `0–0`. O adaptador demonstrativo passou a carregar o vídeo sintético de aproximadamente 3,2 MB como Blob local, revogado ao fechar o material. Isso não adapta nem valida o transporte de gravações grandes no aplicativo completo.
