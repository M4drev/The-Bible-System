# Migrações do banco local

A integração nativa aplica as migrações em ordem, em uma transação, e registra a
versão com `PRAGMA user_version`. Cada conexão habilita chaves estrangeiras.

[0001_reader.sql](0001_reader.sql) cria os registros de snapshots, perfis, livros,
capítulos, versículos, blocos, notas, índice FTS5 e preferências de leitura. A
instalação do acervo usa outra transação. Preservar as migrações aplicadas ao
acrescentar versões.
