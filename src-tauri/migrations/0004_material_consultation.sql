CREATE TABLE material_revision (
  id TEXT PRIMARY KEY, material_id TEXT NOT NULL, title TEXT NOT NULL,
  source_url TEXT NOT NULL, source_hash TEXT NOT NULL, analysis_hash TEXT NOT NULL,
  source_json TEXT NOT NULL, notes_json TEXT NOT NULL, root TEXT NOT NULL,
  active INTEGER NOT NULL CHECK(active IN (0,1))
);
CREATE UNIQUE INDEX active_material_revision ON material_revision(material_id) WHERE active=1;
CREATE TABLE material_cue (
  revision TEXT NOT NULL REFERENCES material_revision(id), ordinal INTEGER NOT NULL,
  start_ms INTEGER NOT NULL, end_ms INTEGER NOT NULL, text TEXT NOT NULL,
  PRIMARY KEY(revision, ordinal), CHECK(start_ms>=0 AND end_ms>start_ms)
);
CREATE INDEX cue_time ON material_cue(revision,start_ms,end_ms);
CREATE VIRTUAL TABLE material_search USING fts5(revision UNINDEXED, cue UNINDEXED, text, tokenize='unicode61 remove_diacritics 2');
CREATE VIRTUAL TABLE material_metadata_search USING fts5(revision UNINDEXED, context_id UNINDEXED, title, people, themes, summary, tokenize='unicode61 remove_diacritics 2');
CREATE TABLE material_context (
  revision TEXT NOT NULL REFERENCES material_revision(id), id TEXT NOT NULL,
  first_cue INTEGER NOT NULL, last_cue INTEGER NOT NULL, data TEXT NOT NULL,
  PRIMARY KEY(revision,id),
  FOREIGN KEY(revision,first_cue) REFERENCES material_cue(revision,ordinal),
  FOREIGN KEY(revision,last_cue) REFERENCES material_cue(revision,ordinal),
  CHECK(first_cue<=last_cue)
);
CREATE TABLE material_mark (
  revision TEXT NOT NULL, id TEXT NOT NULL, context_id TEXT NOT NULL,
  first_cue INTEGER NOT NULL, last_cue INTEGER NOT NULL, data TEXT NOT NULL,
  PRIMARY KEY(revision,id),
  FOREIGN KEY(revision,context_id) REFERENCES material_context(revision,id),
  FOREIGN KEY(revision,first_cue) REFERENCES material_cue(revision,ordinal),
  FOREIGN KEY(revision,last_cue) REFERENCES material_cue(revision,ordinal)
);
CREATE TABLE material_occurrence (
  revision TEXT NOT NULL, id TEXT NOT NULL, mark_id TEXT NOT NULL, data TEXT NOT NULL,
  PRIMARY KEY(revision,id), FOREIGN KEY(revision,mark_id) REFERENCES material_mark(revision,id)
);
CREATE TABLE material_target (
  revision TEXT NOT NULL, id TEXT NOT NULL, occurrence_id TEXT NOT NULL,
  book TEXT NOT NULL, first_chapter INTEGER, last_chapter INTEGER,
  first_verse TEXT, last_verse TEXT, fingerprint TEXT NOT NULL, data TEXT NOT NULL,
  PRIMARY KEY(revision,id), FOREIGN KEY(revision,occurrence_id) REFERENCES material_occurrence(revision,id)
);
CREATE INDEX material_passage ON material_target(book,first_chapter,last_chapter);
CREATE TABLE material_person (
  revision TEXT NOT NULL REFERENCES material_revision(id), id TEXT NOT NULL,
  data TEXT NOT NULL, PRIMARY KEY(revision,id)
);
CREATE TABLE material_theme (
  revision TEXT NOT NULL REFERENCES material_revision(id), id TEXT NOT NULL,
  data TEXT NOT NULL, PRIMARY KEY(revision,id)
);
CREATE TABLE material_theme_link (
  revision TEXT NOT NULL, id TEXT NOT NULL, theme_id TEXT NOT NULL,
  scope TEXT NOT NULL, entity_id TEXT NOT NULL, data TEXT NOT NULL,
  PRIMARY KEY(revision,id), FOREIGN KEY(revision,theme_id) REFERENCES material_theme(revision,id)
);
CREATE TABLE material_media (
  revision TEXT NOT NULL REFERENCES material_revision(id), kind TEXT NOT NULL,
  path TEXT NOT NULL, sha256 TEXT NOT NULL, size_bytes INTEGER NOT NULL,
  PRIMARY KEY(revision,kind)
);
-- Feedback não é parte do pacote e não é apagado ao instalar outra revisão.
CREATE TABLE material_feedback (
  fingerprint TEXT PRIMARY KEY, value TEXT NOT NULL CHECK(value IN ('approved','incorrect')),
  updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
