CREATE TABLE package (
  snapshot TEXT PRIMARY KEY NOT NULL,
  package_id TEXT NOT NULL,
  version INTEGER NOT NULL CHECK (version > 0),
  digest TEXT NOT NULL,
  edition_id TEXT NOT NULL,
  title TEXT NOT NULL,
  abbreviation TEXT NOT NULL,
  language TEXT NOT NULL,
  editorial_status TEXT NOT NULL,
  versification TEXT NOT NULL,
  source_url TEXT NOT NULL,
  source_bytes INTEGER NOT NULL CHECK (source_bytes > 0),
  license TEXT NOT NULL,
  credits TEXT NOT NULL,
  source_notice TEXT NOT NULL,
  UNIQUE (package_id, version)
) STRICT;

CREATE TABLE book (
  snapshot TEXT NOT NULL REFERENCES package(snapshot),
  code TEXT NOT NULL,
  title TEXT NOT NULL,
  abbreviation TEXT NOT NULL,
  ordinal INTEGER NOT NULL CHECK (ordinal > 0),
  PRIMARY KEY (snapshot, code),
  UNIQUE (snapshot, ordinal)
) STRICT;

CREATE TABLE chapter (
  snapshot TEXT NOT NULL,
  book TEXT NOT NULL,
  number INTEGER NOT NULL CHECK (number > 0),
  label TEXT NOT NULL,
  ordinal INTEGER NOT NULL CHECK (ordinal > 0),
  PRIMARY KEY (snapshot, book, number),
  UNIQUE (snapshot, book, ordinal),
  FOREIGN KEY (snapshot, book) REFERENCES book(snapshot, code)
) STRICT;

CREATE TABLE verse (
  id INTEGER PRIMARY KEY,
  snapshot TEXT NOT NULL,
  book TEXT NOT NULL,
  chapter INTEGER NOT NULL,
  label TEXT NOT NULL,
  ordinal INTEGER NOT NULL CHECK (ordinal > 0),
  locator TEXT NOT NULL,
  text TEXT,
  style TEXT NOT NULL,
  paragraph_start INTEGER NOT NULL CHECK (paragraph_start IN (0, 1)),
  UNIQUE (snapshot, book, chapter, ordinal),
  UNIQUE (snapshot, book, chapter, label),
  UNIQUE (snapshot, locator),
  FOREIGN KEY (snapshot, book, chapter) REFERENCES chapter(snapshot, book, number)
) STRICT;

CREATE TABLE block (
  id INTEGER PRIMARY KEY,
  snapshot TEXT NOT NULL,
  book TEXT NOT NULL,
  chapter INTEGER,
  before_verse INTEGER NOT NULL CHECK (before_verse > 0),
  style TEXT NOT NULL,
  text TEXT NOT NULL,
  FOREIGN KEY (snapshot, book) REFERENCES book(snapshot, code),
  FOREIGN KEY (snapshot, book, chapter) REFERENCES chapter(snapshot, book, number)
) STRICT;
CREATE INDEX block_chapter ON block(snapshot, book, chapter, before_verse);

CREATE TABLE note (
  id INTEGER PRIMARY KEY,
  snapshot TEXT NOT NULL,
  book TEXT NOT NULL,
  chapter INTEGER,
  verse_ordinal INTEGER,
  kind TEXT NOT NULL,
  caller TEXT NOT NULL,
  text TEXT NOT NULL,
  CHECK (verse_ordinal IS NULL OR chapter IS NOT NULL),
  FOREIGN KEY (snapshot, book) REFERENCES book(snapshot, code),
  FOREIGN KEY (snapshot, book, chapter) REFERENCES chapter(snapshot, book, number),
  FOREIGN KEY (snapshot, book, chapter, verse_ordinal)
    REFERENCES verse(snapshot, book, chapter, ordinal) DEFERRABLE INITIALLY DEFERRED
) STRICT;
CREATE INDEX note_chapter ON note(snapshot, book, chapter, verse_ordinal);

CREATE TABLE canon (
  snapshot TEXT NOT NULL REFERENCES package(snapshot),
  id TEXT NOT NULL,
  title TEXT NOT NULL,
  PRIMARY KEY (snapshot, id)
) STRICT;

-- source_code pode apontar para um livro indisponível no snapshot.
CREATE TABLE canon_book (
  snapshot TEXT NOT NULL,
  canon TEXT NOT NULL,
  book_id TEXT NOT NULL,
  source_code TEXT NOT NULL,
  ordinal INTEGER NOT NULL CHECK (ordinal > 0),
  PRIMARY KEY (snapshot, canon, book_id),
  UNIQUE (snapshot, canon, source_code),
  UNIQUE (snapshot, canon, ordinal),
  FOREIGN KEY (snapshot, canon) REFERENCES canon(snapshot, id)
) STRICT;

CREATE VIRTUAL TABLE verse_search USING fts5(
  text, tokenize = 'unicode61 remove_diacritics 2'
);

CREATE TABLE reading_preferences (
  id INTEGER PRIMARY KEY CHECK (id = 1),
  value TEXT NOT NULL
) STRICT;
