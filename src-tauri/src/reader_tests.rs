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
    db.pragma_update(None, "user_version", 6).unwrap();
    assert!(migrate(&mut db).is_err());
    let version: u32 = db
        .pragma_query_value(None, "user_version", |row| row.get(0))
        .unwrap();
    assert_eq!(version, 6);
}

#[test]
fn installs_published_snapshot_and_reads_by_real_coverage() {
    let (_directory, path) = setup();
    let library = initialize(&path).unwrap();
    assert_eq!(library.editions.len(), 1);
    let blivre = &library.editions[0];
    assert_eq!(blivre.editorial_status, "published");
    let db = connect(&path).unwrap();
    let counts: (u32, u32, u32, u32) = db
        .query_row(
            "SELECT (SELECT count(*) FROM verse), (SELECT count(*) FROM verse_search),
                (SELECT count(*) FROM chapter), (SELECT count(*) FROM pragma_foreign_key_check)",
            [],
            |row| Ok((row.get(0)?, row.get(1)?, row.get(2)?, row.get(3)?)),
        )
        .unwrap();
    assert_eq!(counts, (31_102, 31_102, 1_189, 0));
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
    location.book_id = "EST".into();
    for canon in ["catholic", "protestant"] {
        location.canon = canon.into();
        let ChapterResult::Available { content } = chapter(&db, &location).unwrap() else {
            panic!("Ester indisponível")
        };
        assert_eq!(content.source_code, "EST");
    }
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
    assert_eq!(reopened.editions.len(), 1);
    let SavedPreferences::Ready { value } = reopened.preferences else {
        panic!("retomada ausente")
    };
    assert_eq!(value.font_size, 24);
    assert_eq!(value.location.unwrap().chapter, 22);
    let db = connect(&path).unwrap();
    assert_eq!(
        db.query_row("SELECT count(*) FROM verse", [], |row| row.get::<_, u32>(0))
            .unwrap(),
        31_102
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
    for canon in ["catholic", "protestant"] {
        let SearchResult::Results { hits, .. } = search(&db, blivre, canon, "Tobit", 0).unwrap()
        else {
            panic!("busca falhou")
        };
        assert!(hits.is_empty());
    }
    assert!(search(&db, "ausente", "protestant", "céus", 0).is_err());
}

#[test]
fn removes_legacy_draft_content_and_preserves_preferences() {
    macro_rules! archived {
        ($file:literal) => {
            include_bytes!(concat!("../../content/archive/bpm/", $file))
        };
    }
    for previous_version in [1, 2] {
        let (_directory, path) = setup();
        let mut db = connect(&path).unwrap();
        db.execute_batch(include_str!("../migrations/0001_reader.sql"))
            .unwrap();
        db.pragma_update(None, "user_version", previous_version)
            .unwrap();
        let draft = crate::package::Resource {
            digest: "6b1e71b9aa20a2eca4375b5b71fee4dc17ae31455b7ad3c46651883249e13630",
            manifest: archived!("manifest.json"),
            files: [
                ("records.jsonl", archived!("records.jsonl")),
                ("credits.txt", archived!("credits.txt")),
                ("source-notice.txt", archived!("source-notice.txt")),
                ("canon-profiles.json", archived!("canon-profiles.json")),
            ],
        };
        let tx = db.transaction().unwrap();
        crate::package::install(&tx, crate::package::INITIAL[0]).unwrap();
        crate::package::install(&tx, draft).unwrap();
        let old_location = Location {
            snapshot: "0e9e168ae34e8a38b98c21186706de04f76013597a5a311b461abc2afe3d2df2".into(),
            canon: "catholic".into(),
            book_id: "TOB".into(),
            chapter: 1,
        };
        save_preferences(
            &tx,
            &Preferences {
                location: Some(old_location),
                font_size: 24,
            },
        )
        .unwrap();
        tx.commit().unwrap();
        let preferences: String = db
            .query_row("SELECT value FROM reading_preferences", [], |r| r.get(0))
            .unwrap();
        migrate(&mut db).unwrap();
        migrate(&mut db).unwrap();
        let counts: (u32, u32, u32, u32, u32) = db
            .query_row(
                "SELECT (SELECT count(*) FROM package),
            (SELECT count(*) FROM verse), (SELECT count(*) FROM verse_search),
            (SELECT count(*) FROM chapter), (SELECT count(*) FROM pragma_foreign_key_check)",
                [],
                |r| Ok((r.get(0)?, r.get(1)?, r.get(2)?, r.get(3)?, r.get(4)?)),
            )
            .unwrap();
        assert_eq!(counts, (1, 31_102, 31_102, 1_189, 0));
        let after: String = db
            .query_row("SELECT value FROM reading_preferences", [], |r| r.get(0))
            .unwrap();
        assert_eq!(preferences, after);
        assert!(matches!(
            saved_preferences(&db).unwrap(),
            SavedPreferences::Unavailable { .. }
        ));
        db.execute(
            "INSERT INTO verse_search(verse_search) VALUES ('integrity-check')",
            [],
        )
        .unwrap();
        drop(db);
        let library = initialize(&path).unwrap();
        assert_eq!(library.editions.len(), 1);
        assert_eq!(library.editions[0].id, "blivre");
    }
}
