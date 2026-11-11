use super::*;

fn setup() -> (tempfile::TempDir, std::path::PathBuf) {
    let directory = tempfile::tempdir().unwrap();
    let path = directory.path().join("test.sqlite3");
    (directory, path)
}

#[test]
fn migrates_once_and_rejects_newer_schemas() {
    let (_directory, path) = setup();
    let mut db = connect(&path).unwrap();
    migrate(&mut db).unwrap();
    migrate(&mut db).unwrap();
    let enabled: bool = db
        .pragma_query_value(None, "foreign_keys", |row| row.get(0))
        .unwrap();
    assert!(enabled);
    db.pragma_update(None, "user_version", 2).unwrap();
    assert!(migrate(&mut db).is_err());
    let version: u32 = db
        .pragma_query_value(None, "user_version", |row| row.get(0))
        .unwrap();
    assert_eq!(version, 2);
}

#[test]
fn installs_both_snapshots_and_reads_by_real_coverage() {
    let (_directory, path) = setup();
    let library = initialize(&path).unwrap();
    assert_eq!(library.editions.len(), 2);
    let blivre = &library.editions[0];
    let bpm = &library.editions[1];
    assert_eq!(bpm.editorial_status, "draft");
    let db = connect(&path).unwrap();
    let counts: (u32, u32, u32, u32) = db
        .query_row(
            "SELECT (SELECT count(*) FROM verse), (SELECT count(*) FROM verse_search),
                (SELECT count(*) FROM chapter), (SELECT count(*) FROM pragma_foreign_key_check)",
            [],
            |row| Ok((row.get(0)?, row.get(1)?, row.get(2)?, row.get(3)?)),
        )
        .unwrap();
    assert_eq!(counts, (69_160, 69_131, 2_591, 0));
    let mut location = Location {
        snapshot: blivre.snapshot.clone(),
        canon: "catholic".into(),
        book_id: "GEN".into(),
        chapter: 1,
    };
    let ChapterResult::Available { content } = chapter(&db, &location).unwrap() else {
        panic!("Gênesis indisponível")
    };
    assert_eq!(content.verses.len(), 31);
    assert!(content.previous.is_none());
    assert_eq!(content.next.as_ref().unwrap().chapter, 2);
    location.book_id = "TOB".into();
    assert!(matches!(
        chapter(&db, &location).unwrap(),
        ChapterResult::Unavailable {
            reason: "book_missing"
        }
    ));
    location.snapshot = bpm.snapshot.clone();
    assert!(matches!(
        chapter(&db, &location).unwrap(),
        ChapterResult::Available { .. }
    ));
    location.book_id = "EST".into();
    let ChapterResult::Available { content } = chapter(&db, &location).unwrap() else {
        panic!("Ester grego indisponível")
    };
    assert_eq!(content.source_code, "ESG");
    location.canon = "protestant".into();
    let ChapterResult::Available { content } = chapter(&db, &location).unwrap() else {
        panic!("Ester indisponível")
    };
    assert_eq!(content.source_code, "EST");
    location.book_id = "REV".into();
    location.chapter = 22;
    let ChapterResult::Available { content } = chapter(&db, &location).unwrap() else {
        panic!("Apocalipse indisponível")
    };
    assert!(content.next.is_none());
    assert!(reference_exists(&db, &location, &["21".into()]).unwrap());
    assert!(!reference_exists(&db, &location, &["99".into()]).unwrap());

    save_preferences(
        &db,
        &Preferences {
            location: Some(location),
            font_size: 24,
        },
    )
    .unwrap();
    drop(db);
    let reopened = initialize(&path).unwrap();
    assert_eq!(reopened.editions.len(), 2);
    let SavedPreferences::Ready { value } = reopened.preferences else {
        panic!("retomada ausente")
    };
    assert_eq!(value.font_size, 24);
    assert_eq!(value.location.unwrap().chapter, 22);
    let db = connect(&path).unwrap();
    assert_eq!(
        db.query_row("SELECT count(*) FROM verse", [], |row| row.get::<_, u32>(0))
            .unwrap(),
        69_160
    );
    db.execute(
        "UPDATE reading_preferences SET value = ?",
        [r#"{"location":null,"fontSize":21}"#],
    )
    .unwrap();
    assert!(matches!(
        saved_preferences(&db).unwrap(),
        SavedPreferences::Invalid
    ));
    db.execute("UPDATE reading_preferences SET value = ?", [r#"{"location":{"snapshot":"removido","canon":"catholic","bookId":"GEN","chapter":1},"fontSize":24}"#]).unwrap();
    assert!(matches!(
        saved_preferences(&db).unwrap(),
        SavedPreferences::Unavailable { .. }
    ));
}

#[test]
fn searches_whole_terms_and_pages_in_the_selected_context() {
    let (_directory, path) = setup();
    let library = initialize(&path).unwrap();
    let blivre = &library.editions[0].snapshot;
    let bpm = &library.editions[1].snapshot;
    let db = connect(&path).unwrap();
    let get = |input, page| search(&db, blivre, "protestant", input, page).unwrap();
    assert!(matches!(get("?!*", 0), SearchResult::NoTerms));
    let SearchResult::Results { hits, has_more } = get("CÉUS, DEUS!", 0) else {
        panic!("sem resultado")
    };
    assert_eq!(hits.len(), 20);
    assert!(has_more);
    assert_eq!(
        (&*hits[0].book_id, hits[0].chapter, &*hits[0].verse_label),
        ("GEN", 1, "1")
    );
    let SearchResult::Results { hits: other, .. } = get("deus ceus", 1) else {
        panic!("sem página seguinte")
    };
    assert_ne!(hits[0].text, other[0].text);
    let SearchResult::Results { hits, .. } = get("inexistente123 OR céus*", 0) else {
        panic!("operador não foi tratado como termo")
    };
    assert!(hits.is_empty());
    let SearchResult::Results { hits, .. } = search(&db, bpm, "catholic", "Tobit", 0).unwrap()
    else {
        panic!("busca falhou")
    };
    assert!(hits.iter().any(|hit| hit.book_id == "TOB"));
    let SearchResult::Results { hits, .. } = search(&db, bpm, "protestant", "Tobit", 0).unwrap()
    else {
        panic!("busca falhou")
    };
    assert!(hits.iter().all(|hit| hit.book_id != "TOB"));
    assert!(search(&db, "ausente", "protestant", "céus", 0).is_err());
}
