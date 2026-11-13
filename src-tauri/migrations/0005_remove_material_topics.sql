-- Conserva os metadados pesquisáveis, retirando apenas a classificação de Assuntos.
CREATE TABLE material_metadata_without_topics AS
  SELECT revision, context_id, title, people, summary FROM material_metadata_search;
DROP TABLE material_metadata_search;
CREATE VIRTUAL TABLE material_metadata_search USING fts5(
  revision UNINDEXED, context_id UNINDEXED, title, people, summary,
  tokenize='unicode61 remove_diacritics 2'
);
INSERT INTO material_metadata_search(revision,context_id,title,people,summary)
  SELECT revision,context_id,title,people,summary FROM material_metadata_without_topics;
DROP TABLE material_metadata_without_topics;
DROP TABLE material_theme_link;
DROP TABLE material_theme;
