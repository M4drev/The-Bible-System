# Revisão de escopo — 11/11/2026

> Registro histórico. O [escopo vigente](../escopo.md) orienta o trabalho atual.

## Antecipação autorizada da T14 — 12/11/2026

O usuário pediu executar agora a ferramenta Python de obtenção, adaptando seu
script `yt_mp3_download`, antes de T08/T09. Este pedido substitui apenas a posição
anterior da T14 na sequência. O recorte inicial é YouTube: múltiplos vídeos,
seleção dos itens de playlists, áudio com qualidade selecionável, vídeo opcional,
VTT em todos os idiomas disponíveis, separação de faixas publicadas/automáticas
e destino escolhido com uma pasta por vídeo. A ferramenta fica separada do leitor
e da categorização por IA. O usuário autorizou testes com materiais descartáveis,
a apagar após a verificação, e fará sua própria conferência manual.

A entrega e os testes estão em [obtenção de materiais](../engenharia/evidencias/obtencao-materiais.md).
Essa antecipação não autoriza iniciar as demais tarefas nem incluir um novo acervo.

Depois do teste manual, o usuário relatou HTTP 429 nas legendas e restringiu a
obtenção de transcrições a **português, espanhol e inglês**, incluindo variantes.
Essa escolha substitui o pedido inicial de todos os idiomas. As faixas publicadas
e automáticas continuam separadas. A ferramenta espera 5 s antes de cada VTT e
interrompe o lote no primeiro 429, preservando os arquivos prontos e registrando
os itens sem tentativa; reduzir solicitações não garante remover um bloqueio ativo.

Na conferência seguinte, o usuário comparou a apresentação de dois VTT do mesmo
vídeo. O obtido do YouTube inclui marcações válidas por palavra e exibição
progressiva. O ajuste da T14 preserva esse original e acrescenta uma cópia legível
com derivação rastreável, incluindo preparação local sem nova obtenção. Isso não
executa a categorização nem decide qual versão a T08 usará como fonte canônica.

## Retirada de recursos e nova sequência — 11/11/2026

O usuário cancelou a T04 antes de commit/push. A implementação de **dicionários**,
o acervo Strong e a instalação de pacotes dessa etapa foram removidos por Git.
Não haverá consulta lexical, morfologia ou alinhamento de palavras no aplicativo.
Para esse estudo, o usuário orientará o uso do **MyBible** em conjunto com este app;
não foi criada integração nem dependência entre os dois. Este é o registro único
da retirada desse recurso.

A restauração usou o commit `09ec672` (T03) como base, com `git restore` nos arquivos
rastreados e `git clean` restrito aos arquivos novos identificados na etapa cancelada.
Foi preservada a regra do `AGENTS.md`: incluir o comando de abertura e orientações
para teste manual ao final de cada implementação. A T04 cancelada não recebeu commit nem push.

A nova sequência prioriza T08, T09, T10 e T11 para preparar, buscar e consultar
materiais. A repetição de T11 no pedido foi tratada como uma única tarefa. Depois
entram T13 (versões bíblicas consolidadas, incluindo avaliação de King James),
T07 (leitura palavra a palavra do texto) e, por último, T05 (APK e testes móveis).
Os IDs existentes foram preservados e não há outro checklist neste documento.
Mapas, assistente local, impressão e identificação de participantes saíram da
sequência atual. O próximo incremento funcional ainda depende da autorização da tarefa.

Vídeos podem ser adicionados e reproduzidos offline, tanto na preparação do acervo
quanto na futura importação de materiais. São opcionais, ocupam mais espaço e devem
ter tamanho/custo de armazenamento indicados antes da obtenção. Áudio e legendas
continuam sendo a alternativa econômica. Não implementar essa funcionalidade nesta revisão.

A BPM, declarada rascunho, foi retirada do build. Seu pacote foi movido para
`content/archive/bpm`, disponível apenas como histórico e fixture de migração;
a receita atual prepara somente BLIVRE. A base não oferece mais os livros adicionais
do perfil católico até a futura escolha de uma edição consolidada que os contenha.
Não foi incluída uma versão substituta sem avaliação.

O banco local utilizado no teste manual estava no schema 2 da etapa cancelada.
Antes da limpeza das tabelas dessa etapa, foi feita cópia de segurança SQLite em
`/tmp/tbs-antes-simplificacao-eer0pqhw/library.sqlite3`; Bíblias e preferências foram
preservadas. É um backup temporário, não um recurso do app nem um backup permanente.
O schema 2 não teve distribuição: a numeração fica reservada, e a migração
[0003](../../src-tauri/migrations/0003_published_editions.sql) aceita as bases anteriores
1/2, retira conteúdos em rascunho e mantém as preferências sem remapear passagens.

## Verificação desta revisão

Verificação no Fedora 44 KDE x86_64, com Node 24.22.1, frontend empacotado,
WebKitWebDriver 2.54.2, tauri-driver 2.1.0 e WebdriverIO 10.2.0. Não foi usado
servidor Vite para comprovar recursos nativos.

| Verificação | Resultado |
| --- | --- |
| `npm run check` e `npm run build` | Aprovados; tipagem, lint e frontend gerado. O build Tauri executou novamente o build frontend com Node 24.22.1. |
| `node --test --test-reporter=spec tests/resolve-passage.test.mjs` | Suíte de resolução de passagens aprovada, com fixtures de ausência e mapeamentos conhecidos/ambíguos. |
| `python3 -B -m unittest discover -s tests/preparation` | Cinco testes aprovados. |
| `python3 -B tools/prepare_initial_bibles.py` | Gera somente BLIVRE; manifesto reproduzido com SHA-256 `6f6dbaafdc289222696c727788db0a50cc4c1683537a6f20a1e0511ca2517646`, sem mudar o pacote ativo. Os bytes do pacote arquivado permaneceram idênticos aos da T03. |
| Rust | `cargo fmt --manifest-path src-tauri/Cargo.toml -- --check`, `cargo check --manifest-path src-tauri/Cargo.toml --locked -j 2` e `cargo clippy --manifest-path src-tauri/Cargo.toml --locked --all-targets -j 2 -- -D warnings` aprovados. |
| `cargo test --manifest-path src-tauri/Cargo.toml --locked --features tauri/custom-protocol -j 2` | Cinco testes nativos aprovados. Incluem bancos anteriores 1/2, retirada de todos os registros/FTS da edição em rascunho, integridade das chaves estrangeiras, preferências preservadas, migração repetida e reabertura sem reinstalar a edição retirada. |
| `npm run desktop:build -- --debug --no-bundle -- --locked -j 2` | Executável Tauri de depuração gerado; permanece o aviso conhecido do identificador provisório `.app` para bundles macOS. |
| Tauri offline | Suíte `tests/reader-fedora.mjs` aprovada em namespace Bubblewrap com somente loopback e sem rota externa. Confere menu básico, uma edição, cânones/cobertura, estado vazio dos materiais, leitura, busca, paginação, fonte, créditos, retomada, preferências inválidas/indisponíveis e erro de banco. O log `no such table: verse_search` é esperado na falha induzida do banco temporário. |
| Instalação de uso | O executável foi aberto e fechado para conferir a atualização do banco real já protegido por backup: schema 3, somente BLIVRE publicada, 31.102 versículos, FKs íntegras e preferências iguais às da cópia de segurança. Nenhuma passagem foi selecionada automaticamente para substituir a removida. |
| Revisão documental | Links locais, sequência e unicidade de IDs, regra do teste manual, ausência de referências operacionais ao recurso cancelado e `git diff --check` conferidos. Revisão validada sobre a base `09ec672`; commit/push da simplificação foram autorizados posteriormente pelo usuário. |

Amostra final com BLIVRE: 66 livros, 1.189 capítulos, 31.102 unidades de verso e
1.456 notas; SQLite novo de 23.752.704 bytes. Abertura com instalação em 3.367 ms,
busca até resultado em 216 ms e reabertura em 996 ms, incluindo comandos/observação
WebDriver. RSS amostrado: aplicativo 163.092 KiB, processo de rede 57.744 KiB e
renderizador 235.020 KiB; páginas compartilhadas podem ser contadas mais de uma vez.
Não são metas nem medições de release. O banco de uso existente pode manter páginas
livres para reutilização depois da exclusão, sem reduzir imediatamente o tamanho do arquivo.

A navegação e o foco por teclado passaram; os alvos amostrados mantiveram pelo menos
44 × 44 CSS px, com contrastes 5,99:1, 5,89:1 e 15:1. Em janela de 380 CSS px, a área
rolável ficou em 380 px, inclusive com fonte raiz a 200% e leitura a 44 px.

Para reproduzir a automação, preparar Node conforme `.nvmrc`, Cargo/tauri-driver
no PATH e informar `TBS_WEBKIT_DRIVER` se necessário:

```sh
TBS_WEBKIT_DRIVER=/home/matheus/.cache/tbs-t03/driver/usr/bin/WebKitWebDriver \
  bwrap --unshare-net --bind / / --dev-bind /dev /dev --setenv TBS_OFFLINE 1 \
  node tests/reader-fedora.mjs
```

O sandbox da sessão restringe NETLINK; o Bubblewrap foi executado fora dele.
Windows, instaladores e APK/A20 não foram validados nesta revisão; permanecem
pendentes no plano. As funcionalidades de materiais, vídeo e leitura focada foram
replanejadas, sem início de implementação nesta revisão.

Para abrir e testar manualmente:

```sh
cd "/home/matheus/Documents/Projects/The Bible System"
./src-tauri/target/debug/the-bible-system
```

Conferir BLIVRE no seletor, escolher cânon/livro/capítulo e buscar uma palavra.
Se a retomada apontava à edição retirada, o aviso de indisponibilidade é esperado.


## Simplificação de Assuntos — 13/11/2026

O usuário solicitou retirar somente a categorização de Assuntos da skill e da
aplicação, e apagar o conteúdo da pasta privada do piloto para fornecer novos
arquivos. A mudança remove cadastros, aliases, vínculos, filtros e hub temáticos;
contextos, citações, relatos, professores, auditoria e busca textual permanecem.
Não implementar outras propostas discutidas na reflexão. Registro técnico e
verificações em [simplificação](simplificacao-assuntos.md).


## Interrupção da validação móvel para refino no PC — 21/12/2026

O usuário decidiu interromper a validação final nos dispositivos móveis (`E03` /
`T05`), incluindo a adaptação móvel em andamento, para refinar antes o que já
existe no PC. O trabalho já verificado no demonstrador do M32 e as pendências do
A20 permanecem registrados em [plano de implementação](plano-implementacao.md)
para retomada posterior.
