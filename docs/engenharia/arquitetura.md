# Arquitetura em uso

Tauri 2 hospeda o frontend React + TypeScript compilado pelo Vite. Rust integra o sistema de arquivos, os processos de mídia e o SQLite nativo. A [composição em App.tsx](../../src/app/App.tsx) fornece os adaptadores às telas.

| Fluxo | Caminho de uma operação no desktop |
| --- | --- |
| Leitura | O leitor pede capítulos ou páginas de resultados ao contrato BibleRepository. O adaptador SQLite chama o núcleo Rust, que instala o pacote BLIVRE, aplica migrações e consulta o banco local. [Leitor nativo](../../src-tauri/src/reader.rs) |
| Download | MaterialExtraction usa o contrato MaterialExtractor. O adaptador Tauri abre a sessão nativa, que coordena o serviço Python e devolve eventos de estimativa, progresso e resultado. O núcleo grava arquivos, VTT e manifesto na pasta escolhida. [Integração nativa](../../src-tauri/src/extraction.rs) |
| Reprodução e corte | ClipStudio usa LocalMaterials para abrir a pasta do usuário, obter mídia local, carregar legendas e exportar com o núcleo Python e FFmpeg. O React mantém controles e prévia. [Integração nativa](../../src-tauri/src/clips.rs) |
| Busca em pregações | SermonSearch usa o contrato SermonSearchClient. O adaptador Tauri abre sessão NDJSON isolada com o worker Python (`tools/sermon-rag`), que mantém o índice LanceDB 768D e o registro de fontes em `app_local_data_dir()/sermon-rag`, invoca `agy` headless sob demanda com cancelamento cooperativo e valida citações no banco; abrir um trecho citado carrega a gravação autorizada por `video_id` no ClipStudio. [Ponte nativa](../../src-tauri/src/sermon_rag.rs) |
| Área de trabalho | A composição monta as abas e injeta o adaptador de persistência do layout. A retomada da leitura também usa preferências do leitor. [Área de trabalho](../../src/features/workspace/) |

Em uma mudança, siga o caminho existente de UI → contrato de aplicação → adaptador. O domínio concentra regras independentes de plataforma. Crie camadas quando houver uma responsabilidade concreta. Aplique migrações em ordem, com chaves estrangeiras ativas, consultas parametrizadas e operações atômicas.

Valide as respostas de IPC e consulte o acervo por capítulo ou página. Preserve esquemas e dados existentes ao manter caminhos que também atenderam ao piloto antigo. Os módulos de consulta em `features/materials` pertencem a esse histórico.

## Regras para operações de mídia

- **Arquivos e processos.** No núcleo nativo, confira se a entrada e o destino resolvidos pertencem à pasta autorizada para a operação, inclusive quando houver links simbólicos. Para um arquivo novo, valide o diretório de destino. Invoque FFmpeg e outras ferramentas diretamente, com os argumentos separados e sem interpolar nomes ou títulos em comandos de shell.
- **Exportação de cortes.** Grave cada corte em um arquivo temporário próprio. Publique o MP4 final somente após o FFmpeg terminar com sucesso e a saída estar pronta. Em falha ou cancelamento, remova o temporário da operação e preserve a gravação e os cortes anteriores.
- **Reprodução e progresso.** Leia a mídia por intervalos conforme o player avança ou o usuário muda de posição. Evite carregar a gravação inteira na memória. Atualize cada estado da interface quando seu valor visível mudar, como a legenda atual ou o percentual de exportação. Ao otimizar, confira os saltos na linha do tempo e a sincronização do VTT.
