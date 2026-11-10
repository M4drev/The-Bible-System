# Adaptadores SQLite

Implementar aqui os adaptadores dos contratos em `features/*/application/ports`.
A interface e o domínio não importam Tauri, drivers ou SQL. `app/` fará a composição.

Ainda não há conexão, driver JavaScript ou repositório implementado. Na primeira
consulta real, escolher a integração Tauri/SQLite, validar retornos desconhecidos
e acrescentar somente as permissões necessárias. Usar parâmetros, transações,
paginação e índices; falha de banco não é biblioteca vazia.

Migrações pertencem a `src-tauri/migrations/`. Não colocar acervos ou bancos pessoais
no código-fonte, em `public/` ou no estado global React. Dados ficam no diretório local
do aplicativo, acessado pela integração nativa.
