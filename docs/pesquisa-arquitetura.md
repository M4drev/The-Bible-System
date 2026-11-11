# Stack consolidada e pesquisa de arquitetura

Data: 10/11/2026. **Stack consolidada: Tauri 2 + React + TypeScript + Vite + SQLite.**
O usuário pediu consolidar no início e testar conforme as implementações, primeiro
no Fedora 44 e depois no Galaxy A20. Não há prova técnica prévia condicionando a escolha.
Escolhas de ferramentas para etapas futuras continuam identificadas como propostas.

## 1. Stack e escolha do React

O usuário confirmou instaladores Windows/Linux e APK no MVP, com preparação online e
uso offline, tendo o Galaxy A20 como referência mínima. A base escolhida é:

| Camada | Escolha | Motivo e contrapartida |
| --- | --- | --- |
| Aplicativo | Tauri 2 | Reaproveita a interface web nos instaláveis; exige ambiente Rust/nativo e testes nas diferentes WebViews. |
| Interface | React + TypeScript + Vite | Componentes HTML/CSS compartilhados entre desktop e APK; exige cuidado com estado, renderizações e dependências. |
| Dados | SQLite nativo, com FTS5 se disponível na compilação | Consultas, relações, transações e busca textual local; exige esquema, índices e migrações. |
| Conteúdo transferível | Pacotes versionados, manifesto JSON e registros JSON/JSONL | Importação validável e evolução de formato; não usar um JSON gigante como banco consultável. |
| Mídias | Arquivos locais referenciados no banco | Evita misturar áudio com registros textuais e permite pacotes opcionais. |
| Preparação de acervo | Ferramenta separada operada no PC com auxílio do Codex | Entrega ao leitor materiais e índices prontos; linguagem e automação serão escolhidas na etapa de ingestão. |
| Testes | Domínio/SQLite; WebdriverIO no aplicativo desktop; Appium + UiAutomator2 no Android | Implementar junto às funcionalidades, primeiro PC e depois APK; configuração e comandos virão com o código. |

Tauri usa a WebView do sistema e aceita interfaces HTML/CSS/JavaScript. Seu plugin SQL
oferece SQLite e migrações. As integrações serão testadas durante a implementação.
[Arquitetura Tauri](https://v2.tauri.app/start/), [plugin SQL](https://v2.tauri.app/plugin/sql/).

**Por que React serve:** permite decompor leitor, seletores e materiais relacionados em
componentes; a interface web pode ser compartilhada entre os invólucros Tauri. A própria
documentação React descreve a combinação com Vite/TypeScript para apps com requisitos
específicos. O produto funciona como cliente local, sem precisar de renderização remota.
[React com Vite](https://react.dev/learn/build-a-react-app-from-scratch),
[Vite no Tauri](https://v2.tauri.app/start/frontend/vite/).

**Contrapartidas:** React tem trabalho de renderização em execução; mudanças de estado
em componentes altos podem provocar trabalho em seus descendentes. Uma árvore com
todos os versículos, efeitos que disparam repetidamente e bibliotecas desnecessárias
podem aumentar esse custo. O app também precisa definir sua navegação e acesso a dados.
[Renderizações no React](https://react.dev/learn/render-and-commit).

Para este projeto, esses custos são administráveis: carregar o capítulo necessário,
consultar SQLite fora da renderização, manter estado próximo dos consumidores e carregar
funcionalidades pesadas sob demanda. Medir e otimizar problemas reais. Não há fundamento
para prometer que React ou Svelte, isoladamente, produzirá melhor autonomia no A20.
React aqui significa React DOM dentro do Tauri; não estamos adotando React Native.

### Alternativas consideradas

| Caminho | Vantagem para este projeto | Custo ou motivo para não ser a primeira proposta |
| --- | --- | --- |
| Tauri em desktop e Android | Uma base visual e menor diversidade de integrações | Validar áudio, arquivos, impressão e retomada no Android; cada sistema ainda exige empacotamento e testes. |
| Tauri desktop + Capacitor Android/iOS | Mantém interface web e usa uma alternativa específica para integrações móveis | Dois invólucros nativos e adaptadores a manter. Reconsiderar se surgir limitação concreta no Tauri móvel. |
| Svelte no lugar de React | Compilação de componentes e interface web compartilhável | Alternativa válida; React foi escolhido conforme a preferência do usuário e o encaixe no projeto. |
| Flutter | Candidato se a experiência móvel orientar todo o projeto | Exige reavaliar a implementação de leitura, seleção textual e impressão. Menos alinhado à proposta atual de interface HTML compartilhada. |
| Electron desktop | Empacota Chromium/Node e oferece ambiente desktop mais uniforme | Distribui seu próprio motor de navegador e não resolve o APK com o mesmo invólucro. |
| PWA | Instalação pelo navegador e uso offline após preparação | Armazenamento sujeito às políticas do navegador; não é mais a distribuição escolhida para o MVP. |

As descrições de capacidades vêm das documentações; a escolha para este produto
é decisão de engenharia, sem afirmar resultados de benchmark.
[Capacitor](https://capacitorjs.com/docs), [React](https://react.dev/learn),
[Flutter web](https://docs.flutter.dev/platform-integration/web/faq),
[Electron](https://www.electronjs.org/docs/latest/).

### HTML local, PWA e instalável

Um arquivo aberto por `file://` pode oferecer um leitor simples, mas não equivale ao
ambiente de uma PWA. Service workers dependem de origem apropriada, como HTTPS ou
localhost. Isso não significa que toda aplicação web precise de internet durante o uso.
[Service workers](https://developer.mozilla.org/en-US/docs/Web/API/Service_Worker_API/Using_Service_Workers).

IndexedDB e OPFS permitem dados locais no navegador, mas estão sujeitos a quotas e
políticas de remoção; persistência e backup precisam ser tratados. SQLite/WASM também
é possível, com escolhas de VFS e restrições de concorrência. Não precisamos introduzir
esse caminho no MVP instalável agora escolhido.
[Armazenamento web](https://developer.mozilla.org/en-US/docs/Web/API/Storage_API/Storage_quotas_and_eviction_criteria),
[SQLite no navegador](https://sqlite.org/wasm/doc/tip/persistence.md).

## 2. Organização da arquitetura

Um aplicativo modular, sem servidor remoto obrigatório:

```text
Preparação no PC: fontes → extração → índices → sugestões de vínculos → revisão → pacotes
                                                                                  ↓
Aplicativo: interface → casos de uso → domínio → adaptadores de SQLite/arquivos/plataforma
```

Primeiro incremento: leitor bíblico, seleção de edição/cânon/livro/capítulo e acesso
aos vínculos locais existentes. A busca textual integra o primeiro leitor. Dicionários entram na etapa seguinte.
Leitura focada, ingestão, importação geral, impressão, mapas e IA vêm posteriormente.
Definir o contrato de relações agora não exige construir o pipeline que o preencherá.

Manter no domínio as identidades de passagem, edição e verbete; o componente visual
não deve saber onde o banco ou o arquivo reside. Mudanças de plataforma ficam nos
adaptadores de armazenamento, áudio, arquivos e impressão. Rust pode começar restrito
à integração nativa; não há necessidade de duplicar toda a regra de negócio.

### Testes conforme a implementação

1. **PC, Fedora 44:** testar regras do domínio e integração com SQLite; automatizar
   navegação no aplicativo Tauri com WebdriverIO. Exercitar os recursos já implementados
   offline, sem exigir áudio, importação ou impressão antes de suas etapas.
2. **Android, após os primeiros testes no PC:** automatizar instalação, abertura e
   navegação do APK com Appium + UiAutomator2. Usar o Galaxy A20 real; emuladores podem
   complementar. Testar interação nativa/WebView, ciclo de vida e persistência.
3. **Outras plataformas:** ampliar cobertura para Windows e demais alvos posteriormente.
   A ausência desses testes não impede iniciar nem consolidar a stack.

WebdriverIO é documentado pelo Tauri para automação desktop. Appium permite automação
Android por UiAutomator2 e tratamento de contextos nativos/WebView. Na configuração
mobile, preparar ADB e a instrumentação necessária da WebView no build de teste,
sem deixá-la exposta no build distribuído. Não confundir emulação de tela no navegador
com teste do aplicativo Android.
[Tauri/WebDriver](https://v2.tauri.app/develop/tests/webdriver/),
[Appium/UiAutomator2](https://appium.io/docs/en/latest/quickstart/uiauto2-driver/),
[contextos Appium](https://appium.io/docs/en/latest/guides/context/).

Tauri documenta distribuição e requisitos de plataforma. A instalação inicial online
permite preparar dependências, mas o pacote final precisa ser testado desconectado.
[Distribuição](https://v2.tauri.app/distribute/),
[pré-requisitos](https://v2.tauri.app/start/prerequisites/),
[Android](https://v2.tauri.app/distribute/google-play/).

## 3. JSON, banco e identidade dos conteúdos

**Recomendação: SQLite para consultar; JSON/JSONL para transportar e inspecionar.**
FTS5 oferece busca textual e ordenação por BM25; isso não é busca semântica. Verificar
se a compilação escolhida inclui a extensão antes de depender dela.
[SQLite FTS5](https://sqlite.org/fts5.html).

Modelo conceitual, com migrações SQL a implementar conforme a etapa:

| Entidade | Responsabilidade |
| --- | --- |
| Edição bíblica | Identificar tradução, idioma, cânon, versificação, origem e condições de uso. |
| Passagem | Identificar livro e intervalo dentro de um sistema de versificação. |
| Texto da edição | Preservar o texto de cada passagem naquela edição. |
| Verbete lexical | Identificador com namespace do dicionário, língua, lema e definições com fonte. |
| Alinhamento lexical | Associar tokens e verbetes quando houver dados confiáveis, inclusive relações muitos-para-muitos. |
| Pessoa/professor | ID estável, nome de exibição, nomes alternativos e links; perfil independente dos arquivos publicados. |
| Professor/material | Associação por cadastro/metadados conhecidos; um ou dois professores por material no acervo inicial, sem identificação de participantes pelo áudio/vídeo. |
| Material/versão/arquivo | Obra, autor, fonte e versão imutável do conteúdo; arquivos de áudio, vídeo ou texto associados. |
| Faixa/segmento | Transcrição ou legenda, idioma, proveniência e posição temporal/textual. |
| Trecho/localizador | Parte identificável de um arquivo/versionamento: intervalo temporal, página ou posição textual. |
| Ocorrência de citação | Vínculo explícito do trecho a um ou mais alvos bíblicos, com evidência e origem do preenchimento. |
| Alvo bíblico | Livro, capítulo, versículo ou intervalo, com sistema de versificação explícito. |
| Tema/princípio | ID estável, nome, descrição e nomes alternativos; categorias descritivas para pesquisa e navegação. |
| Associação temática | Vínculo do tema ao material, trecho ou passagem, com escopo e proveniência explícitos. |
| Outras relações | Extensão futura para lugares e outros conteúdos; relações tipadas preservam integridade e significado. |
| Pacote/arquivo | Versão do pacote, compatibilidade, tamanho, hash e condições de uso. |

Não usar apenas `livro:capítulo:versículo` como identidade universal entre edições.
Prever mapeamentos explícitos de versificação, intervalos e livros presentes apenas
em determinados cânones. Não usar o número Strong como identificador universal de
todo léxico nem inferir alinhamento palavra por palavra por posição.

Pacotes podem conter manifesto JSON, dados JSONL ou bases preparadas e arquivos de
mídia. Detalhar o formato na implementação do importador. Usar hashes para integridade e
deduplicação de arquivos idênticos, sem confundi-los com prova de autoria/confiabilidade.
Separar dados pessoais de pacotes substituíveis; atualizar em transação e preservar revisões.

O grafo visual pode consultar tabelas de entidades/relações. Não há necessidade
demonstrada de banco especializado em grafos. Carregar a vizinhança selecionada,
agrupando visualmente relações se necessário, mas preservando todas as ocorrências.

O contrato detalhado em [relações e importação](relacoes-e-importacao.md) define
“a parte X do arquivo Y cita Z”, a consulta ao abrir uma passagem e a validação de
pacotes futuros. As edições escolhidas estão em [acervo inicial](acervo-inicial.md).

Professores, materiais, trechos, passagens e temas formam a mesma base consultável.
O hub do professor filtra associações cadastradas e materiais disponíveis; o hub temático
consulta associações do material ou de seus trechos; o player lê a sequência temporal
das ocorrências; a Bíblia consulta os alvos dessas mesmas ocorrências. Essas telas
não precisam de cópias independentes dos vínculos nem de IA durante a navegação.

Usar tabelas de associação com chaves estrangeiras e tipos/papéis claros. Extensibilidade
não significa aceitar uma tabela genérica com IDs sem integridade e sem regras de relação.
JSON/JSONL exporta entidades e vínculos por ID; totais de materiais são derivados no
dispositivo receptor. Índices atendem ambos os sentidos da relação e a ordenação temporal.
Identificação de participantes, separação de vozes e atribuição de falantes aos trechos
ficam para uma extensão futura com outras ferramentas de IA; não são dependências
dos hubs, da extração de referências bíblicas nem do player nesta fase.

## 4. Citações sem referência direta

**Etapa futura.** A primeira implementação é o leitor bíblico; não implementar
downloads nem processamento de materiais online agora.

Proposta de processamento em duas etapas: recuperação econômica de candidatos e
verificação contextual. A IA não precisa receber a transcrição inteira em cada chamada.

1. Ler/indexar o texto ao menos uma vez na preparação, preservando segmentos,
   timestamps e idiomas. Não prometer detecção completa sem examinar/indexar o material.
2. Reconhecer referências explícitas com regras de livros, abreviações e intervalos.
3. Para citações sem número, comparar janelas de texto com diferentes edições por
   termos, frases e similaridade aproximada; acrescentar busca semântica se a avaliação justificar.
4. Enviar ao Codex os trechos candidatos, contexto próximo e passagens recuperadas.
   Pedir classificação estruturada, evidência e alternativas, permitindo “sem correspondência”.
5. Validar referências e limites contra o corpus. Separar sugestão de vínculo revisado;
   não aceitar que o modelo invente IDs ou uma edição ausente.
6. Avaliar também amostras que a recuperação não selecionou, para medir citações perdidas.
7. Manter cada ocorrência; uma chave de origem/versão/posição e sua linhagem tornam
   reprocessamentos idempotentes sem apagar citações em outros contextos.

No exemplo fornecido, o trecho de **2:25:19** sugere **Apocalipse 3:10** como candidato,
por combinar perseverança e proteção diante da provação. Esta é uma inferência a
confirmar pelo contexto, não identificação certa da edição ou citação literal.
O versículo pode ser conferido na [Sociedade Bíblica de Portugal](https://www.biblia.pt/biblia/BPT/REV.3).
O tempo inicial corresponde a 8.719 segundos; o fim só deve ser preenchido quando conhecido.

Codex será usado na preparação conforme pedido. A escolha de modelo rápido fica para
um conjunto de avaliação com citações explícitas, paráfrases, alusões, misturas,
transcrições ruins e exemplos negativos. Formato JSON válido não garante vínculo correto.

## 5. IA local e bateria

Minha recomendação para o Galaxy A20 é entregar primeiro recuperação de trechos e
respostas já revisadas, sem geração obrigatória. A Samsung descreve uma configuração
do A20 com 3 GB de RAM e 32 GB de armazenamento; confirmar a variante e o sistema do
aparelho real antes de fixar limites.
[Ficha de lançamento Samsung](https://news.samsung.com/in/samsung-india-launches-galaxy-a20-disrupts-value-segment-with-meaningful-innovations).

Modelos pequenos continuam exigindo memória e computação durante a inferência.
O impacto em bateria depende de hardware, duração, contexto, quantização e runtime;
não há percentual ou velocidade confiável para este app sem medição no aparelho.

Candidatos para experimento posterior, não seleção nem lista dos melhores modelos
atuais: **Qwen3-0.6B** e **Qwen3-1.7B**, em variantes quantizadas compatíveis com o
runtime escolhido. O menor é a primeira hipótese para o A20; o maior pode ser inviável
para a experiência desejada. Avaliar português e fidelidade às fontes com exemplos reais.
Esses modelos oferecem modo sem raciocínio prolongado, que pode ser testado para
respostas curtas. [Modelo 0.6B](https://huggingface.co/Qwen/Qwen3-0.6B),
[modelo 1.7B](https://huggingface.co/Qwen/Qwen3-1.7B).

Busca semântica exige um modelo de embeddings compatível com os índices; ele é uma
escolha separada do modelo gerador. Embeddings do acervo podem ser preparados no PC,
mas consultas semânticas novas ainda exigem processamento local da pergunta.
Preservar busca textual como alternativa independente.

Fluxo proposto: buscar → selecionar evidências → mostrar trechos → opcionalmente
gerar síntese curta com citações → permitir abrir as fontes. Limitar contexto,
interromper geração quando solicitada e evitar execução em segundo plano.
RAG não garante ausência de invenções ou interpretações incorretas; a alternativa
mais controlável é mostrar trechos originais e respostas previamente revisadas.

Medir separadamente leitura parada, navegação, busca, áudio e IA, usando brilho e
condições comparáveis. Registrar memória, latência, aquecimento e consumo medido.
O tamanho dos pesos não representa toda a RAM necessária. “AI Jev” ainda precisa ser identificada.

## 6. Áudio e armazenamento

Proposta para o piloto: comparar áudio original com compressão **Opus mono entre
24 e 40 kbit/s**, avaliando fala, ruído e nomes próprios. A faixa é hipótese de teste,
não promessa de transparência. Opus suporta fala, música, mono e diferentes bitrates.
[Documentação Opus](https://opus-codec.org/).

A 32 kbit/s médios, uma hora ocupa aproximadamente **14,4 MB decimais** de áudio
(`32.000 × 3.600 ÷ 8`), antes do pequeno custo do contêiner. Compressão com perdas
não preserva cada detalhe do original; o critério é a qualidade audível aprovada no piloto.
Preservar o idioma original não exige preservar o codec original.

Testar contêiner, decodificação e busca por tempo em Windows/Linux/Android e considerar
Apple na escolha. Não cortar silêncios nem alterar a linha do tempo inadvertidamente,
pois isso quebraria timestamps. Evitar múltiplas recompressões sucessivas.

Guardar legendas por idioma e proveniência, vinculadas à mesma linha do tempo;
não embutir áudio em JSON/base64. Oferecer seleção de pacotes e tamanhos antes da
importação. A inclusão de materiais requer verificar suas condições de uso/distribuição.
Na interface, agrupar legendas em publicadas e automáticas, identificando ASR/tradução
automática. Vídeos recebidos de outros usuários pertencem à futura importação local;
a regra de baixar apenas áudio se refere à ingestão de fontes online.

## 7. Pesquisa de projetos e acervos abertos — T02

Pesquisa documental e inspeção dirigida de código iniciadas em 10/11/2026, após a
consolidação da stack. A [comparação com fontes e revisões](pesquisa-projetos-abertos.md)
examina AndBible, Ezra, Xiphos, STEPBible e Scrollmapper, formatos e limites de licença.
Nenhum aplicativo de referência foi instalado ou medido e nenhum código foi incorporado.

Recomendação para o primeiro incremento: manter Tauri/React/SQLite; aproveitar padrões
de cobertura por edição, troca de versificação, migrations e preparação externa.
Não incluir SWORD/JSword no runtime apenas para reutilizar os catálogos existentes.
Preparar exportações estruturadas das fontes em JSONL versionado, com créditos,
proveniência e validação antes de uma instalação transacional local.

A busca textual offline foi incluída pelo usuário na primeira entrega; backup fica
para depois. Recorte e critérios em [primeiro leitor](primeiro-leitor.md); contrato
proposto em [pacote inicial](pacote-biblico-inicial.md). A composição e os tons da
[proposta visual](design/leitor-proposta.png) foram aprovados pelo usuário. Os [snapshots, perfis e limites](acervo-inicial.md#snapshots-e-conferência-t02) foram
conferidos e o usuário adiou a NVA. A instalação nativa de BLIVRE e BPM no
primeiro leitor está registrada na [entrega da T03](leitor-offline-fedora.md).

`AGENTS.md` é a convenção reconhecida pelo Codex para orientações do projeto; o arquivo
criado aqui mantém as regras; o checklist único fica no [plano de implementação](plano-implementacao.md).
[Documentação oficial do AGENTS.md](https://learn.chatgpt.com/docs/agent-configuration/agents-md).
