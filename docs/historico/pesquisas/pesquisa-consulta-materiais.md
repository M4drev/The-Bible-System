# Pesquisa para a consulta de materiais — T09

> Registro histórico. O [escopo vigente](../../escopo.md) orienta o trabalho atual.

Consulta em 13/11/2026, após a stack consolidada e antes da integração dependente.
Complementa a [pesquisa inicial](pesquisa-projetos-abertos.md). As conclusões de
engenharia abaixo não significam execução ou benchmark dos projetos externos.

## Referências abertas e consequências

O [Audiobookshelf](https://github.com/advplyr/audiobookshelf) organiza audiolivros e
podcasts com biblioteca, capítulos e progresso. Foram lidos README, licença GPL-3.0
e os componentes
[PlayerTrackBar.vue](https://github.com/advplyr/audiobookshelf/blob/master/client/components/player/PlayerTrackBar.vue) e
[PlayerUi.vue](https://github.com/advplyr/audiobookshelf/blob/master/client/components/player/PlayerUi.vue).
O primeiro separa eventos de seek e representação do progresso; o segundo distingue
tempo no arquivo, capítulo atual e controles. Ambos derivam a apresentação das
posições recebidas. Não copiar seu código nem adotar servidor, contas, sincronização
ou frontend Vue. Nesta aplicação, o evento real da mídia e as posições registradas
alimentam a timeline; navegar em uma marcação não corta o contexto original.

Os arquivos foram consultados em `master`; não há revisão fixada para reutilização
de código. A árvore de `client/components/player` consultada tinha SHA Git
`4cd19c9b541d17a24b120d6832fad530ff7ebfc2`. Algumas URLs iniciais de README/componente
não existiam; foram corrigidas pela árvore do repositório. Não se tiraram conclusões
de arquivos que retornaram 404.

O README do [FreeTube](https://github.com/FreeTubeApp/FreeTube) foi consultado como
referência de cliente de vídeo; a tentativa de um caminho de componente retornou
404. Sua implementação interna não foi auditada e não fundamenta decisões de
transcrição, busca ou codecs nesta entrega.

A pesquisa anterior de AndBible, Ezra, Xiphos e STEPBible continua pertinente para
referências, cobertura e consulta local. Nenhum esquema de numeração desses
projetos foi convertido em identidade universal das citações do piloto.

## Busca e evidência

A [documentação FTS5](https://sqlite.org/fts5.html) fundamenta índices separados para
texto e metadados e tokenização Unicode com remoção de diacríticos. O índice não
é busca semântica nem certificado de correspondência bíblica. Consultas e filtros
continuam parametrizados; os termos digitados não ativam operadores FTS.
O texto dos resultados vem dos cues da fonte, e os vínculos temáticos revelam seu
escopo em vez de atribuir um assunto a todas as falas de um professor.

## Mídia e transporte

O [padrão HTML](https://html.spec.whatwg.org/multipage/media.html#media-elements)
define eventos e seek dos elementos de mídia. A consulta da timeline acompanha
esses eventos, sem relógio simulado quando pausado. O formato de arquivo não
garante codec disponível na WebView: a execução no Fedora é necessária.

Foram consultadas as referências oficiais de
[convertFileSrc](https://v2.tauri.app/reference/javascript/api/namespacecore/#convertfilesrc),
[escopos](https://v2.tauri.app/security/scope/) e
[protocolo de assets](https://v2.tauri.app/security/asset-protocol/).
O primeiro experimento com escopo por arquivo e protocolo `asset://` falhou no
WebKitGTK com erro 4, reproduzindo a limitação relatada no repositório Tauri:
[issue 3725](https://github.com/tauri-apps/tauri/issues/3725) e
[issue 15472](https://github.com/tauri-apps/tauri/issues/15472).

A consequência foi substituir apenas o transporte por HTTP em loopback, com arquivo
pré-validado, token efêmero, tamanho finito e intervalos de bytes. Não servir o
frontend por um novo servidor nem expor diretórios. A API de
[Response do tiny_http](https://docs.rs/tiny_http/0.12.0/tiny_http/struct.Response.html)
foi consultada para fornecer um leitor em fluxo e tamanho explícito. O transporte
e o player continuam sujeitos à validação real descrita no [registro da T09](../consulta-materiais-t09.md).


## Abas e divisões da área de estudo

A revisão visual solicitada pelo usuário usa as referências de Xiphos e Obsidian
para uma composição de painéis, cada um com suas abas. O novo `DESIGN.md` fornece
as cores semânticas, linhas finas, títulos serifados e controles compactos. Sua
composição de página promocional é adaptada à área de trabalho do leitor.

O [padrão de divisória do WAI-ARIA APG](https://www.w3.org/WAI/ARIA/apg/patterns/windowsplitter/)
orienta separadores focáveis, orientação, valor e ajustes pelo teclado. Os atalhos
de setas, Home/End e Enter complementam o arraste por mouse. Abas também oferecem
setas, e F6 alterna os painéis. A organização pode ser feita pelo menu de cada
painel, sem exigir arraste.

A documentação de [preservação de estado do React](https://react.dev/learn/preserving-and-resetting-state)
fundamenta manter os conteúdos das abas como irmãos com chaves estáveis. A árvore
de divisões calcula suas posições; mover uma aba muda sua geometria sem remontar
o elemento de áudio/vídeo. Essa escolha é verificada no executável, incluindo
identidade do elemento e tempo de reprodução. Não foi acrescentada biblioteca de docking.
