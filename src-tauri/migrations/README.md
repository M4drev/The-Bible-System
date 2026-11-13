# Migrações do banco local

A integração nativa aplica as migrações em ordem, em uma transação, e registra a
versão com `PRAGMA user_version`. Cada conexão habilita chaves estrangeiras.

[0001_reader.sql](0001_reader.sql) cria os registros de snapshots, perfis, livros,
capítulos, versículos, blocos, notas, índice FTS5 e preferências de leitura. A
instalação do acervo usa outra transação. Preservar as migrações aplicadas ao
acrescentar versões.

A 0002 está reservada ao incremento cancelado. A
[0003](0003_published_editions.sql) remove edições em rascunho, preservando
preferências. A [0004](0004_material_consultation.sql) adiciona a consulta dos
materiais e índices FTS5. A avaliação pessoal fica separada dos registros
compartilhados e é preservada ao instalar novas revisões.


A migração `0005_remove_material_topics.sql` retira as tabelas de Assuntos e
reconstrói o FTS de metadados sem a coluna temática, preservando os demais campos.
Cues, contextos, ocorrências, professores, mídias e feedback não são apagados.
A instalação nova também passa por essa sequência; o schema atual é 5.
