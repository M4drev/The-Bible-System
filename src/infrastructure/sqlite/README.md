# Adaptador SQLite

O [adaptador Tauri](TauriBibleRepository.ts) implementa o contrato
[BibleRepository](../../features/bible/application/ports/BibleRepository.ts) e
valida os retornos recebidos via IPC. A composição em [App.tsx](../../app/App.tsx)
fornece o adaptador ao leitor.

As consultas parametrizadas, as migrações e as transações rodam na integração
nativa. O aplicativo guarda a biblioteca e as preferências no diretório local
de dados da aplicação. O React recebe o catálogo do perfil e carrega um capítulo
ou uma página de resultados por consulta.
