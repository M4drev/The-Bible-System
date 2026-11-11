#[cfg(test)]
#[path = "package_tests.rs"]
mod tests;

use std::collections::BTreeMap;

use rusqlite::{params, OptionalExtension, Transaction};
use serde::Deserialize;
use sha2::{Digest, Sha256};

pub type PackageResult<T> = Result<T, Box<dyn std::error::Error + Send + Sync>>;

#[derive(Clone, Copy)]
pub struct Resource {
    pub digest: &'static str,
    pub manifest: &'static [u8],
    pub files: [(&'static str, &'static [u8]); 4],
}

macro_rules! resource {
    ($name:literal, $digest:literal) => {{
        macro_rules! file {
            ($file:literal) => {
                include_bytes!(concat!("../../content/packages/", $name, "/", $file))
            };
        }
        Resource {
            digest: $digest,
            manifest: file!("manifest.json"),
            files: [
                ("records.jsonl", file!("records.jsonl")),
                ("credits.txt", file!("credits.txt")),
                ("source-notice.txt", file!("source-notice.txt")),
                ("canon-profiles.json", file!("canon-profiles.json")),
            ],
        }
    }};
}

pub const INITIAL: [Resource; 2] = [
    resource!(
        "blivre",
        "6f6dbaafdc289222696c727788db0a50cc4c1683537a6f20a1e0511ca2517646"
    ),
    resource!(
        "bpm",
        "6b1e71b9aa20a2eca4375b5b71fee4dc17ae31455b7ad3c46651883249e13630"
    ),
];

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Manifest {
    schema_version: u32,
    package_id: String,
    package_version: u32,
    edition_id: String,
    snapshot_id: String,
    title: String,
    abbreviation: String,
    language: String,
    editorial_status: String,
    versification_id: String,
    source: Source,
    rights: String,
    coverage: BTreeMap<String, Coverage>,
    records: BTreeMap<String, u32>,
    files: Vec<FileEntry>,
    mappings: Vec<serde_json::Value>,
    preparation: Preparation,
}

#[derive(Deserialize)]
struct Source {
    url: String,
    sha256: String,
    bytes: i64,
}

#[derive(Deserialize)]
struct Preparation {
    recipe: String,
    version: u32,
}

#[derive(Debug, Default, PartialEq, Eq, Deserialize)]
struct Coverage {
    chapters: u32,
    verses: u32,
    note_only: u32,
}

#[derive(Deserialize)]
struct FileEntry {
    path: String,
    bytes: usize,
    sha256: String,
}

#[derive(Deserialize)]
struct Canon {
    id: String,
    title: String,
    books: Vec<CanonBook>,
}

#[derive(Deserialize)]
struct CanonBook {
    book_id: String,
    source_code: String,
}

#[derive(Deserialize)]
#[serde(tag = "type", rename_all = "snake_case", deny_unknown_fields)]
enum Record {
    Book {
        code: String,
        title: String,
        abbreviation: String,
        ordinal: u32,
    },
    Chapter {
        book_code: String,
        number: u32,
        source_label: String,
        ordinal: u32,
    },
    Verse {
        book_code: String,
        chapter: u32,
        label: String,
        ordinal: u32,
        source_locator: String,
        text: Option<String>,
        style: String,
        paragraph_start: bool,
    },
    Block {
        book_code: String,
        chapter: Option<u32>,
        before_verse_ordinal: u32,
        style: String,
        text: String,
    },
    Note {
        book_code: String,
        chapter: Option<u32>,
        verse_ordinal: Option<u32>,
        kind: String,
        caller: String,
        text: String,
    },
}

fn hash(bytes: &[u8]) -> String {
    format!("{:x}", Sha256::digest(bytes))
}

fn require(condition: bool, message: &'static str) -> PackageResult<()> {
    if condition {
        Ok(())
    } else {
        Err(message.into())
    }
}

fn nonempty(values: &[&str]) -> PackageResult<()> {
    require(
        values.iter().all(|v| !v.trim().is_empty()),
        "Campo obrigatório vazio",
    )
}

impl Resource {
    fn file(&self, path: &str) -> PackageResult<&str> {
        let bytes = self
            .files
            .iter()
            .find(|file| file.0 == path)
            .ok_or("Arquivo desconhecido no pacote")?
            .1;
        Ok(std::str::from_utf8(bytes)?)
    }

    fn validate_files(&self, manifest: &Manifest) -> PackageResult<()> {
        require(
            manifest.files.len() == self.files.len(),
            "Inventário de arquivos inválido",
        )?;
        require(
            self.files.iter().map(|file| file.1.len()).sum::<usize>() <= 128 * 1024 * 1024,
            "Pacote acima do limite de tamanho",
        )?;
        for (path, bytes) in self.files {
            let mut entries = manifest.files.iter().filter(|entry| entry.path == path);
            let entry = entries
                .next()
                .ok_or("Arquivo obrigatório ausente no manifesto")?;
            require(
                entries.next().is_none()
                    && bytes.len() == entry.bytes
                    && hash(bytes) == entry.sha256,
                "Inventário, tamanho ou hash do arquivo inválido",
            )?;
        }
        Ok(())
    }
}

pub fn install(tx: &Transaction<'_>, resource: Resource) -> PackageResult<()> {
    require(
        hash(resource.manifest) == resource.digest,
        "Manifesto diferente do fixado no build",
    )?;
    let manifest: Manifest = serde_json::from_slice(resource.manifest)?;
    require(
        manifest.schema_version == 1
            && manifest.package_version > 0
            && manifest.mappings.is_empty(),
        "Versão ou mapeamento do pacote incompatível",
    )?;
    nonempty(&[
        &manifest.package_id,
        &manifest.edition_id,
        &manifest.title,
        &manifest.abbreviation,
        &manifest.language,
        &manifest.editorial_status,
        &manifest.versification_id,
        &manifest.source.url,
        &manifest.rights,
        &manifest.preparation.recipe,
    ])?;
    require(
        manifest.snapshot_id == manifest.source.sha256
            && manifest.snapshot_id.len() == 64
            && manifest.snapshot_id.bytes().all(|b| b.is_ascii_hexdigit())
            && manifest.source.bytes > 0
            && manifest.preparation.version > 0,
        "Origem ou snapshot inválido",
    )?;
    let known: Option<String> = tx
        .query_row(
            "SELECT digest FROM package WHERE package_id = ? AND version = ?",
            params![manifest.package_id, manifest.package_version],
            |row| row.get(0),
        )
        .optional()?;
    if let Some(digest) = known {
        require(
            digest == resource.digest,
            "Conflito com pacote instalado da mesma versão",
        )?;
        return Ok(());
    }
    resource.validate_files(&manifest)?;
    let credits = resource.file("credits.txt")?;
    nonempty(&[credits])?;
    let snapshot = manifest.snapshot_id.as_str();
    tx.execute(
        "INSERT INTO package VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
        params![
            snapshot,
            manifest.package_id,
            manifest.package_version,
            resource.digest,
            manifest.edition_id,
            manifest.title,
            manifest.abbreviation,
            manifest.language,
            manifest.editorial_status,
            manifest.versification_id,
            manifest.source.url,
            manifest.source.bytes,
            manifest.rights,
            credits,
            resource.file("source-notice.txt")?
        ],
    )?;

    let mut counts = BTreeMap::new();
    let mut coverage = BTreeMap::<String, Coverage>::new();
    let mut indexed = 0;
    for (index, line) in resource.file("records.jsonl")?.lines().enumerate() {
        require(
            line.len() <= 1024 * 1024,
            "Linha acima do limite de tamanho",
        )?;
        let record = serde_json::from_str(line)
            .map_err(|error| format!("Registro {} inválido: {error}", index + 1))?;
        let kind = insert_record(tx, snapshot, record, &mut coverage, &mut indexed)
            .map_err(|error| format!("Registro {} inválido: {error}", index + 1))?;
        *counts.entry(kind.to_owned()).or_insert(0u32) += 1;
        require(
            counts.get("book").copied().unwrap_or(0) <= 1_000
                && counts.get("verse").copied().unwrap_or(0) <= 100_000,
            "Pacote acima do limite de registros",
        )?;
    }
    require(
        counts == manifest.records
            && coverage == manifest.coverage
            && coverage
                .values()
                .all(|book| book.chapters > 0 && book.verses > 0),
        "Cobertura ou contagem divergente do manifesto",
    )?;
    validate_index_and_order(tx, snapshot, indexed)?;

    let canons: Vec<Canon> = serde_json::from_str(resource.file("canon-profiles.json")?)?;
    require(
        canons.iter().any(|c| c.id == "protestant") && canons.iter().any(|c| c.id == "catholic"),
        "Perfis iniciais ausentes",
    )?;
    for canon in canons {
        nonempty(&[&canon.id, &canon.title])?;
        require(
            !canon.books.is_empty() && canon.books.len() <= 1_000,
            "Perfil sem livros ou acima do limite",
        )?;
        tx.execute(
            "INSERT INTO canon VALUES (?, ?, ?)",
            params![snapshot, canon.id, canon.title],
        )?;
        for (index, book) in canon.books.into_iter().enumerate() {
            nonempty(&[&book.book_id, &book.source_code])?;
            tx.execute(
                "INSERT INTO canon_book VALUES (?, ?, ?, ?, ?)",
                params![
                    snapshot,
                    canon.id,
                    book.book_id,
                    book.source_code,
                    i64::try_from(index + 1)?
                ],
            )?;
        }
    }
    Ok(())
}

fn insert_record(
    tx: &Transaction<'_>,
    snapshot: &str,
    record: Record,
    coverage: &mut BTreeMap<String, Coverage>,
    indexed: &mut u32,
) -> PackageResult<&'static str> {
    Ok(match record {
        Record::Book {
            code,
            title,
            abbreviation,
            ordinal,
        } => {
            nonempty(&[&code, &title, &abbreviation])?;
            tx.prepare_cached("INSERT INTO book VALUES (?, ?, ?, ?, ?)")?
                .execute(params![snapshot, code, title, abbreviation, ordinal])?;
            coverage.insert(code, Coverage::default());
            "book"
        }
        Record::Chapter {
            book_code,
            number,
            source_label,
            ordinal,
        } => {
            nonempty(&[&source_label])?;
            tx.prepare_cached("INSERT INTO chapter VALUES (?, ?, ?, ?, ?)")?
                .execute(params![snapshot, book_code, number, source_label, ordinal])?;
            coverage
                .get_mut(&book_code)
                .ok_or("Livro não declarado")?
                .chapters += 1;
            "chapter"
        }
        Record::Verse {
            book_code,
            chapter,
            label,
            ordinal,
            source_locator,
            text,
            style,
            paragraph_start,
        } => {
            nonempty(&[&label, &source_locator, &style])?;
            require(
                source_locator
                    .strip_prefix(&format!("{book_code}.{chapter}."))
                    .is_some_and(|locator| {
                        locator == label
                            || label
                                .split_once('-')
                                .is_some_and(|(start, _)| start == locator)
                    }),
                "Localizador divergente",
            )?;
            tx.prepare_cached("INSERT INTO verse(snapshot, book, chapter, label, ordinal, locator, text, style, paragraph_start) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)")?
                .execute(params![snapshot, book_code, chapter, label, ordinal, source_locator, text.as_deref(), style, paragraph_start])?;
            let book = coverage.get_mut(&book_code).ok_or("Livro não declarado")?;
            book.verses += 1;
            if let Some(text) = text {
                nonempty(&[&text])?;
                tx.prepare_cached("INSERT INTO verse_search(rowid, text) VALUES (?, ?)")?
                    .execute(params![tx.last_insert_rowid(), text])?;
                *indexed += 1;
            } else {
                book.note_only += 1;
            }
            "verse"
        }
        Record::Block {
            book_code,
            chapter,
            before_verse_ordinal,
            style,
            text,
        } => {
            nonempty(&[&style, &text])?;
            tx.prepare_cached("INSERT INTO block(snapshot, book, chapter, before_verse, style, text) VALUES (?, ?, ?, ?, ?, ?)")?
                .execute(params![snapshot, book_code, chapter, before_verse_ordinal, style, text])?;
            "block"
        }
        Record::Note {
            book_code,
            chapter,
            verse_ordinal,
            kind,
            caller,
            text,
        } => {
            nonempty(&[&kind, &text])?;
            tx.prepare_cached("INSERT INTO note(snapshot, book, chapter, verse_ordinal, kind, caller, text) VALUES (?, ?, ?, ?, ?, ?, ?)")?
                .execute(params![snapshot, book_code, chapter, verse_ordinal, kind, caller, text])?;
            "note"
        }
    })
}

fn validate_index_and_order(
    tx: &Transaction<'_>,
    snapshot: &str,
    indexed: u32,
) -> PackageResult<()> {
    let ordered: bool = tx.query_row(
        "SELECT NOT EXISTS(SELECT 1 FROM book WHERE snapshot = ?1 GROUP BY snapshot HAVING max(ordinal) <> count(*))
            AND NOT EXISTS(SELECT 1 FROM chapter WHERE snapshot = ?1 GROUP BY book HAVING max(ordinal) <> count(*))
            AND NOT EXISTS(SELECT 1 FROM verse WHERE snapshot = ?1 GROUP BY book, chapter HAVING max(ordinal) <> count(*))
            AND NOT EXISTS(SELECT 1 FROM chapter c WHERE c.snapshot = ?1 AND NOT EXISTS(
                SELECT 1 FROM verse v WHERE (v.snapshot, v.book, v.chapter) = (c.snapshot, c.book, c.number)))",
        [snapshot], |row| row.get(0),
    )?;
    require(ordered, "Ordem inválida ou capítulo sem versículos")?;
    let markers_have_notes: bool = tx.query_row(
        "SELECT NOT EXISTS(SELECT 1 FROM verse v WHERE v.snapshot = ? AND v.text IS NULL
             AND NOT EXISTS(SELECT 1 FROM note n WHERE
                (n.snapshot, n.book, n.chapter, n.verse_ordinal) = (v.snapshot, v.book, v.chapter, v.ordinal)))",
        [snapshot],
        |row| row.get(0),
    )?;
    require(
        markers_have_notes,
        "Marcador de versículo sem nota correspondente",
    )?;
    let count: u32 = tx.query_row(
        "SELECT count(*) FROM verse_search f JOIN verse v ON v.id = f.rowid WHERE v.snapshot = ?",
        [snapshot],
        |row| row.get(0),
    )?;
    require(count == indexed, "Contagem do índice de busca divergente")?;
    tx.execute(
        "INSERT INTO verse_search(verse_search) VALUES ('integrity-check')",
        [],
    )?;
    Ok(())
}
