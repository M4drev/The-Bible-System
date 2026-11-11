use super::*;
use crate::reader::{connect, migrate};
use rusqlite::{Connection, TransactionBehavior};
use serde_json::json;

const VALID_RECORDS: &[u8] = br#"{"type":"book","code":"SYN","title":"Synthetic","abbreviation":"Syn","ordinal":1}
{"type":"chapter","book_code":"SYN","number":1,"source_label":"1","ordinal":1}
{"type":"verse","book_code":"SYN","chapter":1,"label":"2-3","ordinal":1,"source_locator":"SYN.1.2","style":"p","paragraph_start":true,"text":"Texto artificial."}
{"type":"note","book_code":"SYN","chapter":1,"verse_ordinal":1,"kind":"f","caller":"+","text":"lexemafora"}
"#;

fn fixture(version: u32, records: &'static [u8], schema: u32) -> Resource {
    let files = [
        ("records.jsonl", records),
        ("credits.txt", &b"Fixture artificial sem fonte biblica."[..]),
        ("source-notice.txt", &b""[..]),
        ("canon-profiles.json", &br#"[
            {"id":"protestant","title":"Protestante","books":[{"book_id":"SYN","source_code":"SYN"}]},
            {"id":"catholic","title":"Catolico","books":[{"book_id":"SYN","source_code":"SYN"}]}
        ]"#[..]),
    ];
    let snapshot = format!("{version:064x}");
    let inventory: Vec<_> = files
        .iter()
        .map(|(path, bytes)| {
            json!({
                "path": path, "bytes": bytes.len(), "sha256": hash(bytes),
            })
        })
        .collect();
    let manifest = json!({
        "schema_version":schema,"package_id":"fixture:reader","package_version":version,
        "edition_id":"fixture:reader","snapshot_id":snapshot,"title":"Fixture artificial",
        "abbreviation":"FIX","language":"pt-BR","editorial_status":"fixture","versification_id":"fixture:system",
        "source":{"url":"fixture:local","sha256":snapshot,"bytes":100},"rights":"fixture",
        "coverage":{"SYN":{"chapters":1,"verses":1,"note_only":0}},
        "records":{"book":1,"chapter":1,"verse":1,"note":1},"files":inventory,"mappings":[],
        "preparation":{"recipe":"fixture:local","version":1}
    });
    let manifest = serde_json::to_vec(&manifest).unwrap().leak();
    Resource {
        digest: hash(manifest).leak(),
        manifest,
        files,
    }
}

fn attempt(db: &mut Connection, resource: Resource) -> PackageResult<()> {
    let tx = db.transaction_with_behavior(TransactionBehavior::Immediate)?;
    install(&tx, resource)?;
    tx.commit()?;
    Ok(())
}

fn counts(db: &Connection) -> (u32, u32, u32) {
    db.query_row(
        "SELECT (SELECT count(*) FROM package), (SELECT count(*) FROM verse), (SELECT count(*) FROM verse_search)",
        [], |row| Ok((row.get(0)?, row.get(1)?, row.get(2)?)),
    ).unwrap()
}

#[test]
fn installation_is_atomic_and_idempotent() {
    let directory = tempfile::tempdir().unwrap();
    let path = directory.path().join("library.sqlite3");
    let mut db = connect(&path).unwrap();
    migrate(&mut db).unwrap();
    let original = fixture(1, VALID_RECORDS, 1);
    attempt(&mut db, original).unwrap();
    attempt(&mut db, original).unwrap();
    assert_eq!(counts(&db), (1, 1, 1));

    let changed = String::from_utf8_lossy(VALID_RECORDS).replace("Texto artificial", "Outra frase");
    let conflict = attempt(&mut db, fixture(1, changed.into_bytes().leak(), 1)).unwrap_err();
    assert!(conflict.to_string().contains("Conflito"));

    let mut corrupt = fixture(2, VALID_RECORDS, 1);
    corrupt.files[1].1 = b"hash invalido";
    assert!(attempt(&mut db, corrupt).is_err());
    assert!(attempt(&mut db, fixture(2, b"\xff", 1)).is_err());
    assert!(attempt(&mut db, fixture(2, VALID_RECORDS, 2)).is_err());

    let bad_fk = String::from_utf8_lossy(VALID_RECORDS)
        .replace("\"verse_ordinal\":1", "\"verse_ordinal\":99");
    assert!(attempt(&mut db, fixture(2, bad_fk.into_bytes().leak(), 1))
        .unwrap_err()
        .to_string()
        .contains("FOREIGN KEY"));
    let short = &VALID_RECORDS[..VALID_RECORDS.iter().position(|b| *b == b'\n').unwrap()];
    assert!(attempt(&mut db, fixture(2, short, 1))
        .unwrap_err()
        .to_string()
        .contains("Cobertura"));

    {
        let interrupted = db.transaction().unwrap();
        install(&interrupted, fixture(2, VALID_RECORDS, 1)).unwrap();
        assert_eq!(counts(&interrupted), (2, 2, 2));
    }
    drop(db);
    let db = connect(&path).unwrap();
    assert_eq!(counts(&db), (1, 1, 1));
    let result =
        crate::reader::search(&db, &format!("{:064x}", 1), "protestant", "lexemafora", 0).unwrap();
    assert!(matches!(result, crate::reader::SearchResult::Results { hits, .. } if hits.is_empty()));
}
