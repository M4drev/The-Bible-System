# Pesquisa de projetos abertos — E02/T02

> Registro histórico. O [escopo vigente](../../escopo.md) orienta o trabalho atual.

Consulta em 10/11/2026, após a consolidação da stack. Foram lidos documentos oficiais,
árvores de repositórios e os arquivos indicados abaixo. Nenhum desses aplicativos foi
instalado ou executado; testes de terceiros e desempenho não foram reproduzidos.
As recomendações são conclusões para este projeto, não aprovação de reutilização de código.

## Comparação e aproveitamento

| Projeto e evidência | Arquitetura, dados e licença | Aproveitamento proposto e limites |
| --- | --- | --- |
| [AndBible](https://github.com/AndBible/and-bible), commit `7e73c11508f32e4f531d531f6d5b110dd2a1f204` da branch `current-stable` | Leitor offline com integração JSword e interface de leitura Vue/WebView; arquivos inspecionados declaram GPL-3.0 ou posterior. Licenças de módulos são separadas. | Estudar cobertura e troca de documento; não portar a infraestrutura Android/JSword nem a interface Vue para o Tauri/React. |
| [Ezra Bible App](https://github.com/ezra-bible-app/ezra-bible-app), commit `62ac9e185012263b7e2c05dc6d6902581996f2cf` | README descreve Electron/Cordova, JavaScript, SQLite e SWORD. O modelo inspecionado declara GPL-2.0 ou posterior. | Aproveitar a separação entre backend, persistência e componentes; não adotar seu esquema de referências como identidade universal nem trocar a stack. |
| [Xiphos](https://github.com/crosswire/xiphos), commit `905762aa1d6fbd8432b540f34fa5cf6eaf86dc57` | Aplicativo GTK/C/C++, Linux/Windows e módulos SWORD. O gerenciador inspecionado declara GPL-2.0 ou posterior. | Estudar instalação separada da leitura e apresentação dos metadados do módulo. Não integrar GTK/SWORD ao runtime deste incremento. |
| [STEPBible](https://github.com/STEPBible/step) e [licença](https://github.com/STEPBible/step/blob/master/LICENSE.md) | Repositório organizado em módulos de núcleo, dados, servidor e interface; licença BSD de três cláusulas. Os [dados](https://github.com/STEPBible/STEPBible-Data) têm declaração própria CC BY 4.0 e dados de versificação. | Referência para investigar mapeamentos entre versões; não supor equivalência automática entre traduções portuguesas. README/árvore/licença consultados; lógica interna e testes não auditados. |
| [Scrollmapper bible_databases](https://github.com/scrollmapper/bible_databases), commit `59b18c5af5845728c275d5b7178ad0d024172b1f` | Conversões para SQLite/JSON e outros formatos; licença MIT na raiz, avisos de conteúdo por tradução. README alerta sobre mudança de esquema após a branch 2024. | Exemplo de preparação fora do leitor. Preferir fontes originais das edições selecionadas; não usar o banco pronto como prova de licença, versificação ou fidelidade. |

Os hashes acima identificam os commits consultados, não versões instaladas ou
snapshots bíblicos. A análise não mediu cadência de manutenção, cobertura real de
idiomas, suporte de cada módulo aos cânones ou qualidade dos testes. A existência de
branches, testes e migrations não demonstra funcionamento no Fedora ou no A20.
STEPBible foi consultado em `master`, sem revisão fixada para reutilização.

## Inspeção de código e consequências

**AndBible:** [DocumentControl.kt](https://github.com/AndBible/and-bible/blob/7e73c11508f32e4f531d531f6d5b110dd2a1f204/app/src/main/java/net/bible/android/control/document/DocumentControl.kt)
converte referências para a versificação do documento antes de consultar cobertura e
trata exceções de módulos ausentes/corrompidos. Há ressalva explícita sobre índices
que alegam cobertura incorreta. Consequência: validar cobertura contra os registros
do snapshot; metadados de catálogo sozinhos não bastam. O
[teste OSIS](https://github.com/AndBible/and-bible/blob/7e73c11508f32e4f531d531f6d5b110dd2a1f204/app/bibleview-js/src/__tests__/osis.spec.js)
usa XML/resultado esperado e cenários de renderização. Aproveitar a ideia de fixtures
com saída verificável; criar as nossas, sem copiar corpus, implementação ou testes.

**Ezra:** [versereference.js](https://github.com/ezra-bible-app/ezra-bible-app/blob/62ac9e185012263b7e2c05dc6d6902581996f2cf/app/backend/database/models/versereference.js)
modela capítulo/versículo inteiros e números absolutos ingleses/hebraicos; contém
tabelas de deslocamentos e correções de referências persistidas. O projeto também
mantém migrations ordenadas. Consequência: nossa identidade deve incluir versificação,
rótulo original e snapshot; um deslocamento ou posição absoluta não resolve todos os
cânones. Não copiar consultas por concatenação: entradas nas nossas fronteiras serão
validadas e consultas parametrizadas.

**Xiphos:** [module_manager.cc](https://github.com/crosswire/xiphos/blob/905762aa1d6fbd8432b540f34fa5cf6eaf86dc57/src/backend/module_manager.cc)
separa catálogo/instalação de módulos e oferece consulta de entradas da configuração.
Consequência: instalar pacotes será um fluxo explícito, cancelável; leitura e créditos
usarão apenas os dados locais. Não ligar atualização de catálogo à abertura do capítulo.

**Scrollmapper:** [sqlite_generator.py](https://github.com/scrollmapper/bible_databases/blob/59b18c5af5845728c275d5b7178ad0d024172b1f/generators/sqlite/sqlite_generator.py)
lê JSON integralmente, usa tabelas por tradução e versículos inteiros. É útil como
referência de conversão, mas essas escolhas não atendem diretamente nossos limites de
memória, rótulos compostos e proveniência. Usaremos leitura incremental no preparo e
na instalação, tabelas relacionais estáveis e validação por edição/snapshot.

Nenhum código de terceiros foi incorporado. Uma adoção futura exige registrar arquivo,
revisão, avisos e condições específicas; licença do programa não licencia seus módulos.

## Formatos e fontes

| Formato / fonte primária | Vantagem e cuidado | Destino neste projeto |
| --- | --- | --- |
| [USFM 3.1.1](https://docs.usfm.bible/usfm/3.1.1/index.html) | Marcadores de livros, capítulos, versos, notas, poesia e numeração alternativa. Separar notas do texto; não extrair tudo com uma regex. A URL `latest` consultada aponta a uma versão preliminar 3.2. | Candidato de preparação das fontes, com versão/dialeto real identificados. Não prometer suporte geral no leitor. |
| [USFX](https://ebible.org/usfx/) | XML relacionado ao USFM, oferecido pelo eBible; marcadores podem atravessar parágrafos, portanto a hierarquia XML não equivale sempre a livro/capítulo/versículo. | Candidato preferido para inspecionar BLIVRE/BPM por parser incremental, preservando conteúdo misto, notas e localizadores. USFX e USX são formatos distintos. |
| [USX 3.0](https://ubsicap.github.io/usx/) | XML associado ao USFM, com schema e elementos próprios. | Alternativa caso a fonte disponibilize uma revisão identificada. Não interpretar um arquivo USFX como USX. |
| [OSIS 2.1.1](https://crosswire.org/osis/) | Padrão XML usado pelo ecossistema SWORD, com ferramentas de importação/exportação. | Referência para futuras entradas; não adicionar mais um conversor ao primeiro pacote sem necessidade. |
| JSON/JSONL próprio | Manifesto e registros legíveis; exigem contrato, referências e limites claros. | Entrada normalizada do leitor, produzida no PC. Especificação em [pacote inicial](../pacote-biblico-inicial.md). |
| SQLite de terceiros | Rápido para consultas, mas extensão não define esquema nem segurança. | Não executar SQL/schema de pacotes. Nosso banco será construído por migrations e comandos do app. |

Inferência: preparar as fontes em pacotes JSONL permite manter a instalação do leitor
pequena e independente de USFM/USFX, sem antecipar o importador geral da T10.
Não serão executados scripts, templates ou HTML provenientes das fontes.

## Busca e verificação

A [documentação FTS5](https://sqlite.org/fts5.html) descreve indexação local, tokenizer
Unicode, remoção de diacríticos e paginação por consultas. Proposta: índice derivado por
versículo, texto original separado, busca na edição/cânon selecionados, consulta somente
ao enviar o formulário e resultados limitados. Confirmar FTS5 na biblioteca nativa
usada pelo aplicativo, não apenas no SQLite do sistema.

O [Tauri documenta WebdriverIO](https://v2.tauri.app/develop/tests/webdriver/) e tanto
servidor embutido de automação quanto `tauri-driver`. Para o Fedora, escolher a
configuração mínima que exercite o executável real com SQLite e pacotes, sem mocks
das operações cuja integridade está sendo validada. Instrumentação de testes não
pode ficar acessível no build de distribuição. Esta consulta não é uma instalação
nem execução da automação.

A pesquisa não substitui a revisão dos snapshots: créditos, contagens, rótulos,
notas e correspondências só podem ser confirmados sobre os bytes obtidos.
