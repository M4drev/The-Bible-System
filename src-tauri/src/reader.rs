#[cfg(test)]
#[path = "reader_tests.rs"]
mod tests;

use std::{path::Path, time::Duration};

use rusqlite::{params, Connection, OptionalExtension, Row, TransactionBehavior};
use serde::{Deserialize, Serialize};

use crate::package::{self, PackageResult};

#[derive(Serialize)]
#[serde(rename_all = "camelCase")]
pub struct Edition {
    id: String,
    snapshot: String,
    title: String,
    abbreviation: String,
    language: String,
    editorial_status: String,
    versification_id: String,
    source_url: String,
    license: String,
    credits: String,
    source_notice: String,
}

#[derive(Serialize)]
pub struct Canon {
    id: String,
    title: String,
}

#[derive(Serialize)]
#[serde(rename_all = "camelCase")]
pub struct Book {
    id: String,
    source_code: String,
    title: Option<String>,
}

#[derive(Serialize)]
pub struct Catalog {
    canons: Vec<Canon>,
    books: Vec<Book>,
}

#[derive(Clone, Debug, Deserialize, Serialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct Location {
    pub snapshot: String,
    pub canon: String,
    pub book_id: String,
    pub chapter: u32,
}

#[derive(Serialize)]
#[serde(rename_all = "camelCase")]
pub struct Verse {
    source_label: String,
    ordinal: u32,
    source_locator: String,
    text: Option<String>,
    style: String,
    paragraph_start: bool,
}

#[derive(Serialize)]
#[serde(rename_all = "camelCase")]
pub struct Block {
    id: i64,
    before_verse: u32,
    style: String,
    text: String,
}

#[derive(Serialize)]
#[serde(rename_all = "camelCase")]
pub struct Note {
    id: i64,
    verse_ordinal: Option<u32>,
    kind: String,
    caller: String,
    text: String,
}

#[derive(Serialize)]
#[serde(rename_all = "camelCase")]
pub struct Chapter {
    source_code: String,
    book_title: String,
    source_label: String,
    verses: Vec<Verse>,
    blocks: Vec<Block>,
    notes: Vec<Note>,
    previous: Option<Location>,
    next: Option<Location>,
}

#[derive(Serialize)]
#[serde(tag = "status", rename_all = "snake_case")]
pub enum ChapterResult {
    Available { content: Box<Chapter> },
    Unavailable { reason: &'static str },
}

#[derive(Serialize)]
#[serde(rename_all = "camelCase")]
pub struct ChapterOption {
    number: u32,
    source_label: String,
}

#[derive(Serialize)]
#[serde(rename_all = "camelCase")]
pub struct SearchHit {
    book_id: String,
    book_title: String,
    chapter: u32,
    chapter_label: String,
    verse_label: String,
    ordinal: u32,
    text: String,
}

#[derive(Serialize)]
#[serde(
    tag = "status",
    rename_all = "snake_case",
    rename_all_fields = "camelCase"
)]
pub enum SearchResult {
    NoTerms,
    Results {
        hits: Vec<SearchHit>,
        has_more: bool,
    },
}

#[derive(Deserialize, Serialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct Preferences {
    pub location: Option<Location>,
    pub font_size: u32,
}

#[derive(Serialize)]
#[serde(tag = "status", rename_all = "snake_case")]
pub enum SavedPreferences {
    Absent,
    Invalid,
    Unavailable { value: Preferences },
    Ready { value: Preferences },
}

#[derive(Serialize)]
pub struct Library {
    editions: Vec<Edition>,
    preferences: SavedPreferences,
}

pub fn connect(path: &Path) -> PackageResult<Connection> {
    let conn = Connection::open(path)?;
    conn.busy_timeout(Duration::from_secs(10))?;
    conn.pragma_update(None, "foreign_keys", true)?;
    Ok(conn)
}

pub fn migrate(conn: &mut Connection) -> PackageResult<()> {
    let tx = conn.transaction_with_behavior(TransactionBehavior::Immediate)?;
    let version: u32 = tx.pragma_query_value(None, "user_version", |r| r.get(0))?;
    match version {
        0 => {
            tx.execute_batch(include_str!("../migrations/0001_reader.sql"))?;
            tx.pragma_update(None, "user_version", 1)?;
        }
        1..=5 => {}
        _ => return Err("A versão do banco local é incompatível".into()),
    }
    if version < 3 {
        tx.execute_batch(include_str!("../migrations/0003_published_editions.sql"))?;
        tx.pragma_update(None, "user_version", 3)?;
    }
    if version < 4 {
        tx.execute_batch(include_str!("../migrations/0004_material_consultation.sql"))?;
        tx.pragma_update(None, "user_version", 4)?;
    }
    if version < 5 {
        tx.execute_batch(include_str!(
            "../migrations/0005_remove_material_topics.sql"
        ))?;
        tx.pragma_update(None, "user_version", 5)?;
    }
    tx.commit()?;
    Ok(())
}

pub fn initialize(path: &Path) -> PackageResult<Library> {
    std::fs::create_dir_all(path.parent().ok_or("Diretório de dados indisponível")?)?;
    let mut conn = connect(path)?;
    migrate(&mut conn)?;
    let tx = conn.transaction_with_behavior(TransactionBehavior::Immediate)?;
    for resource in package::INITIAL {
        package::install(&tx, resource)?;
    }
    tx.commit()?;
    let mut statement = conn.prepare(
        "SELECT edition_id, snapshot, title, abbreviation, language, editorial_status,
                versification, source_url, license, credits, source_notice
         FROM package ORDER BY edition_id, version DESC",
    )?;
    let editions = statement
        .query_map([], |row| {
            Ok(Edition {
                id: row.get(0)?,
                snapshot: row.get(1)?,
                title: row.get(2)?,
                abbreviation: row.get(3)?,
                language: row.get(4)?,
                editorial_status: row.get(5)?,
                versification_id: row.get(6)?,
                source_url: row.get(7)?,
                license: row.get(8)?,
                credits: row.get(9)?,
                source_notice: row.get(10)?,
            })
        })?
        .collect::<rusqlite::Result<_>>()?;
    Ok(Library {
        editions,
        preferences: saved_preferences(&conn)?,
    })
}

fn require_context(conn: &Connection, snapshot: &str, canon: &str) -> PackageResult<()> {
    let valid: bool = conn.query_row(
        "SELECT EXISTS(SELECT 1 FROM canon WHERE snapshot = ? AND id = ?)",
        params![snapshot, canon],
        |row| row.get(0),
    )?;
    if valid {
        Ok(())
    } else {
        Err("Edição ou cânon indisponível".into())
    }
}

pub fn catalog(conn: &Connection, snapshot: &str, canon: Option<&str>) -> PackageResult<Catalog> {
    let mut statement =
        conn.prepare("SELECT id, title FROM canon WHERE snapshot = ? ORDER BY id DESC")?;
    let canons = statement
        .query_map([snapshot], |row| {
            Ok(Canon {
                id: row.get(0)?,
                title: row.get(1)?,
            })
        })?
        .collect::<rusqlite::Result<Vec<_>>>()?;
    if canons.is_empty() {
        return Err("Edição indisponível".into());
    }

    let books = if let Some(canon) = canon {
        require_context(conn, snapshot, canon)?;
        let mut statement = conn.prepare(
            "SELECT cb.book_id, cb.source_code, b.title FROM canon_book cb
             LEFT JOIN book b ON (b.snapshot, b.code) = (cb.snapshot, cb.source_code)
             WHERE cb.snapshot = ? AND cb.canon = ? ORDER BY cb.ordinal",
        )?;
        let rows = statement.query_map(params![snapshot, canon], |row| {
            Ok(Book {
                id: row.get(0)?,
                source_code: row.get(1)?,
                title: row.get(2)?,
            })
        })?;
        rows.collect::<rusqlite::Result<_>>()?
    } else {
        Vec::new()
    };
    Ok(Catalog { canons, books })
}

pub fn chapters(
    conn: &Connection,
    snapshot: &str,
    canon: &str,
    book: &str,
) -> PackageResult<Vec<ChapterOption>> {
    require_context(conn, snapshot, canon)?;
    let mut statement = conn.prepare(
        "SELECT c.number, c.label FROM canon_book cb JOIN chapter c
         ON (c.snapshot, c.book) = (cb.snapshot, cb.source_code)
         WHERE cb.snapshot = ? AND cb.canon = ? AND cb.book_id = ? ORDER BY c.ordinal",
    )?;
    let rows = statement.query_map(params![snapshot, canon, book], |row| {
        Ok(ChapterOption {
            number: row.get(0)?,
            source_label: row.get(1)?,
        })
    })?;
    Ok(rows.collect::<rusqlite::Result<_>>()?)
}

fn chapter_label(conn: &Connection, location: &Location) -> rusqlite::Result<Option<String>> {
    conn.query_row(
        "SELECT c.label FROM canon_book cb JOIN chapter c ON (c.snapshot, c.book) = (cb.snapshot, cb.source_code)
         WHERE cb.snapshot = ? AND cb.canon = ? AND cb.book_id = ? AND c.number = ?",
        params![location.snapshot, location.canon, location.book_id, location.chapter], |row| row.get(0),
    ).optional()
}

pub fn chapter(conn: &Connection, location: &Location) -> PackageResult<ChapterResult> {
    let installed: bool = conn.query_row(
        "SELECT EXISTS(SELECT 1 FROM package WHERE snapshot = ?)",
        [&location.snapshot],
        |row| row.get(0),
    )?;
    if !installed {
        return Ok(ChapterResult::Unavailable {
            reason: "edition_not_installed",
        });
    }
    require_context(conn, &location.snapshot, &location.canon)?;
    let book: Option<(String, String, u32)> = conn
        .query_row(
            "SELECT b.code, b.title, cb.ordinal FROM canon_book cb
         JOIN book b ON (b.snapshot, b.code) = (cb.snapshot, cb.source_code)
         WHERE cb.snapshot = ? AND cb.canon = ? AND cb.book_id = ?",
            params![location.snapshot, location.canon, location.book_id],
            |row| Ok((row.get(0)?, row.get(1)?, row.get(2)?)),
        )
        .optional()?;
    let Some((code, book_title, book_order)) = book else {
        return Ok(ChapterResult::Unavailable {
            reason: "book_missing",
        });
    };
    let chapter: Option<(String, u32)> = conn
        .query_row(
            "SELECT label, ordinal FROM chapter WHERE snapshot = ? AND book = ? AND number = ?",
            params![location.snapshot, code, location.chapter],
            |row| Ok((row.get(0)?, row.get(1)?)),
        )
        .optional()?;
    let Some((source_label, chapter_order)) = chapter else {
        return Ok(ChapterResult::Unavailable {
            reason: "chapter_missing",
        });
    };
    let args = params![location.snapshot, code, location.chapter];
    let mut statement = conn.prepare(
        "SELECT label, ordinal, locator, text, style, paragraph_start FROM verse
         WHERE snapshot = ? AND book = ? AND chapter = ? ORDER BY ordinal",
    )?;
    let verses = statement
        .query_map(args, |row| {
            Ok(Verse {
                source_label: row.get(0)?,
                ordinal: row.get(1)?,
                source_locator: row.get(2)?,
                text: row.get(3)?,
                style: row.get(4)?,
                paragraph_start: row.get(5)?,
            })
        })?
        .collect::<rusqlite::Result<Vec<_>>>()?;
    if verses.is_empty() {
        return Err("Capítulo instalado sem versículos".into());
    }

    let editorial_args = params![
        location.snapshot,
        code,
        location.chapter,
        chapter_order == 1
    ];
    let mut statement = conn.prepare(
        "SELECT id, before_verse, style, text FROM block WHERE snapshot = ?1 AND book = ?2
         AND (chapter = ?3 OR (?4 AND chapter IS NULL)) ORDER BY chapter, before_verse, id",
    )?;
    let blocks = statement
        .query_map(editorial_args, |row| {
            Ok(Block {
                id: row.get(0)?,
                before_verse: row.get(1)?,
                style: row.get(2)?,
                text: row.get(3)?,
            })
        })?
        .collect::<rusqlite::Result<_>>()?;
    let mut statement = conn.prepare(
        "SELECT id, verse_ordinal, kind, caller, text FROM note WHERE snapshot = ?1 AND book = ?2
         AND (chapter = ?3 OR (?4 AND chapter IS NULL)) ORDER BY chapter, verse_ordinal, id",
    )?;
    let notes = statement
        .query_map(editorial_args, |row| {
            Ok(Note {
                id: row.get(0)?,
                verse_ordinal: row.get(1)?,
                kind: row.get(2)?,
                caller: row.get(3)?,
                text: row.get(4)?,
            })
        })?
        .collect::<rusqlite::Result<_>>()?;
    Ok(ChapterResult::Available {
        content: Box::new(Chapter {
            source_code: code,
            book_title,
            source_label,
            verses,
            blocks,
            notes,
            previous: adjacent(conn, location, book_order, chapter_order, false)?,
            next: adjacent(conn, location, book_order, chapter_order, true)?,
        }),
    })
}

fn adjacent(
    conn: &Connection,
    location: &Location,
    book_order: u32,
    chapter_order: u32,
    forward: bool,
) -> rusqlite::Result<Option<Location>> {
    let (operator, order) = if forward { (">", "ASC") } else { ("<", "DESC") };
    conn.query_row(
        &format!(
            "SELECT cb.book_id, c.number FROM canon_book cb JOIN chapter c
         ON (c.snapshot, c.book) = (cb.snapshot, cb.source_code)
         WHERE cb.snapshot = ? AND cb.canon = ? AND (cb.ordinal, c.ordinal) {operator} (?, ?)
         ORDER BY cb.ordinal {order}, c.ordinal {order} LIMIT 1",
        ),
        params![location.snapshot, location.canon, book_order, chapter_order],
        |row| {
            Ok(Location {
                book_id: row.get(0)?,
                chapter: row.get(1)?,
                ..location.clone()
            })
        },
    )
    .optional()
}

pub fn reference_exists(
    conn: &Connection,
    location: &Location,
    verse_labels: &[String],
) -> PackageResult<bool> {
    if verse_labels.len() > 2 {
        return Err("Referência inválida".into());
    }
    if chapter_label(conn, location)?.is_none() {
        return Ok(false);
    }
    let mut statement = conn.prepare(
        "SELECT EXISTS(SELECT 1 FROM canon_book cb JOIN verse v
         ON (v.snapshot, v.book) = (cb.snapshot, cb.source_code)
         WHERE cb.snapshot = ? AND cb.canon = ? AND cb.book_id = ? AND v.chapter = ? AND v.label = ?)",
    )?;
    for label in verse_labels {
        let present: bool = statement.query_row(
            params![
                location.snapshot,
                location.canon,
                location.book_id,
                location.chapter,
                label
            ],
            |row| row.get(0),
        )?;
        if !present {
            return Ok(false);
        }
    }
    Ok(true)
}

fn search_expression(conn: &Connection, input: &str) -> PackageResult<Option<String>> {
    if input.chars().count() > 200 {
        return Err("A busca aceita até 200 caracteres".into());
    }
    // O próprio tokenizer do índice decide o que conta como termo.
    conn.execute_batch(
        "CREATE VIRTUAL TABLE temp.query_tokens USING fts5(text, tokenize = 'unicode61 remove_diacritics 2');
         CREATE VIRTUAL TABLE temp.query_vocabulary USING fts5vocab(query_tokens, 'row');",
    )?;
    conn.execute("INSERT INTO temp.query_tokens(text) VALUES (?)", [input])?;
    let mut statement = conn.prepare("SELECT term FROM temp.query_vocabulary ORDER BY term")?;
    let terms = statement
        .query_map([], |row| row.get::<_, String>(0))?
        .map(|term| term.map(|s| format!("\"{}\"", s.replace('"', "\"\""))))
        .collect::<rusqlite::Result<Vec<_>>>()?;
    drop(statement);
    conn.execute_batch("DROP TABLE temp.query_vocabulary; DROP TABLE temp.query_tokens;")?;
    Ok((!terms.is_empty()).then(|| terms.join(" AND ")))
}

pub fn search(
    conn: &Connection,
    snapshot: &str,
    canon: &str,
    input: &str,
    page: u32,
) -> PackageResult<SearchResult> {
    require_context(conn, snapshot, canon)?;
    let Some(expression) = search_expression(conn, input)? else {
        return Ok(SearchResult::NoTerms);
    };
    let mut statement = conn.prepare(
        "SELECT cb.book_id, b.title, c.number, c.label, v.label, v.ordinal, v.text
         FROM verse_search JOIN verse v ON v.id = verse_search.rowid
         JOIN canon_book cb ON (cb.snapshot, cb.source_code) = (v.snapshot, v.book)
         JOIN book b ON (b.snapshot, b.code) = (v.snapshot, v.book)
         JOIN chapter c ON (c.snapshot, c.book, c.number) = (v.snapshot, v.book, v.chapter)
         WHERE verse_search MATCH ?1 AND v.snapshot = ?2 AND cb.canon = ?3
         ORDER BY cb.ordinal, c.ordinal, v.ordinal, v.id LIMIT 21 OFFSET ?4",
    )?;
    let mut hits = statement
        .query_map(
            params![expression, snapshot, canon, i64::from(page) * 20],
            search_hit,
        )?
        .collect::<rusqlite::Result<Vec<_>>>()?;
    let has_more = hits.len() > 20;
    hits.truncate(20);
    Ok(SearchResult::Results { hits, has_more })
}

fn search_hit(row: &Row<'_>) -> rusqlite::Result<SearchHit> {
    Ok(SearchHit {
        book_id: row.get(0)?,
        book_title: row.get(1)?,
        chapter: row.get(2)?,
        chapter_label: row.get(3)?,
        verse_label: row.get(4)?,
        ordinal: row.get(5)?,
        text: row.get(6)?,
    })
}

fn valid_font(value: u32) -> bool {
    (16..=32).contains(&value) && value.is_multiple_of(2)
}

fn saved_preferences(conn: &Connection) -> PackageResult<SavedPreferences> {
    let raw: Option<String> = conn
        .query_row(
            "SELECT value FROM reading_preferences WHERE id = 1",
            [],
            |row| row.get(0),
        )
        .optional()?;
    let Some(raw) = raw else {
        return Ok(SavedPreferences::Absent);
    };
    let Ok(value) = serde_json::from_str::<Preferences>(&raw) else {
        return Ok(SavedPreferences::Invalid);
    };
    if !valid_font(value.font_size) {
        return Ok(SavedPreferences::Invalid);
    }
    if let Some(location) = &value.location {
        if chapter_label(conn, location)?.is_none() {
            return Ok(SavedPreferences::Unavailable { value });
        }
    }
    Ok(SavedPreferences::Ready { value })
}

pub fn save_preferences(conn: &Connection, value: &Preferences) -> PackageResult<()> {
    if !valid_font(value.font_size) {
        return Err("Tamanho de fonte inválido".into());
    }
    if let Some(location) = &value.location {
        if chapter_label(conn, location)?.is_none() {
            return Err("A passagem não está disponível para retomada".into());
        }
    }
    conn.execute(
        "INSERT INTO reading_preferences VALUES (1, ?) ON CONFLICT(id) DO UPDATE SET value = excluded.value",
        [serde_json::to_string(value)?],
    )?;
    Ok(())
}
