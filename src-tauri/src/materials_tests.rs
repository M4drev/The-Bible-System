use super::*;

// Textos e metadados sintéticos autorais; nenhum conteúdo privado é necessário.
fn fixture() -> (tempfile::TempDir, Value) {
    let directory = tempfile::tempdir().unwrap();
    let vtt = "WEBVTT\n\n00:00:00.000 --> 00:00:02.000\nCoragem e esperança.\n\n00:00:02.000 --> 00:00:04.000\nRelato pessoal sobre esperança.\n\n00:00:05.000 --> 00:00:07.000\nCoragem novamente.\n";
    fs::write(directory.path().join("readable.vtt"), vtt).unwrap();
    fs::write(directory.path().join("manifest.json"), "{}").unwrap();
    let target = json!({"id":"target:1","scope":"verse_range","book_id":"JOS","start":{"chapter":1,"verse":"9"},"end":{"chapter":1,"verse":"9"},"address_origin":"spoken","certainty":"candidate","versification_id":null,"quoted_edition_id":null});
    let occurrence = json!({"id":"occ:1","mark_id":"mark:1","relation_kind":"explicit","role":"main","spoken_reference":"Josué 1:9","target_mode":"single","targets":[target],"rationale":"Exemplo sintético","review_status":"suggested"});
    let mut repeated = occurrence.clone();
    repeated["id"] = json!("occ:2");
    repeated["mark_id"] = json!("mark:3");
    repeated["targets"][0]["id"] = json!("target:2");
    let pilot = json!({
        "format":"tbs.local-consultation","schema_version":2,"revision_id":"revision:1","analysis_sha256":"",
        "processing":{"id":"processing:1"},
        "source":{"material_id":"synthetic:material","material_version_id":"version:1","title":"Título sintético","url":"https://example.invalid/material","transcript_path":"readable.vtt","transcript_sha256":digest(vtt.as_bytes()),"raw_path":"readable.vtt","raw_sha256":digest(vtt.as_bytes()),"map_path":"manifest.json","map_sha256":digest(b"{}"),"representation":"readable","manifest_sha256":digest(b"{}"),"language":"pt","generation":"automatic_transcription","track_id":"track:1","distribution_permission":"not_verified","media_alignment":"unverified"},
        "contexts":[{"id":"context:1","selector":[1,3],"title":"Contexto contínuo","summary":"Síntese de preparação","categories":["explanation"],"resumes_context_id":null}],
        "marks":[{"id":"mark:1","context_id":"context:1","selector":[1,1],"kind":"citation","title":"Citação"},{"id":"mark:2","context_id":"context:1","selector":[2,2],"kind":"testimony","title":"Relato"},{"id":"mark:3","context_id":"context:1","selector":[3,3],"kind":"resumption","title":"Retomada"}],
        "occurrences":[occurrence,repeated],
        "cues":parse_vtt(vtt).unwrap(),
        "people":[{"id":"person:1","name":"Pessoa um","aliases":[],"links":[]},{"id":"person:2","name":"Pessoa dois","aliases":[],"links":[]}],
        "person_material_links":[{"person_id":"person:1","material_id":"synthetic:material","basis":"user_metadata"},{"person_id":"person:2","material_id":"synthetic:material","basis":"user_metadata"}],
        "media":[],"notes":["Fonte sintética"]
    });
    (directory, pilot)
}

fn write_pilot(root: &Path, mut value: Value) {
    let mut original = value.clone();
    original["format"] = json!("tbs.transcript-categorization");
    let analysis = serde_json::to_vec(&original).unwrap();
    fs::write(root.join("categorization.json"), &analysis).unwrap();
    value["analysis_sha256"] = json!(digest(&analysis));
    fs::write(
        root.join("consultation.json"),
        serde_json::to_vec(&value).unwrap(),
    )
    .unwrap();
}

fn database() -> Connection {
    let mut db = Connection::open_in_memory().unwrap();
    db.pragma_update(None, "foreign_keys", true).unwrap();
    crate::reader::migrate(&mut db).unwrap();
    db
}

fn request() -> Search {
    Search::default()
}

#[test]
fn searches_groups_repetitions_counts_and_scope_offline() {
    let (root, pilot) = fixture();
    write_pilot(root.path(), pilot);
    let mut db = database();
    install(&mut db, root.path()).unwrap();
    install(&mut db, root.path()).unwrap();
    let catalog = catalog(&db).unwrap();
    assert_eq!(catalog["materials"].as_array().unwrap().len(), 1);
    assert_eq!(catalog["people"][0]["count"], 1);
    assert_eq!(catalog["people"][1]["count"], 1);
    assert!(catalog.get("themes").is_none());
    assert_eq!(
        search(&db, &request()).unwrap()["hits"]
            .as_array()
            .unwrap()
            .len(),
        1
    );
    let mut req = request();
    req.query = "esperanca".into();
    assert_eq!(search(&db, &req).unwrap()["hits"][0]["reason"], "text");
    req.query = "inexistente".into();
    assert_eq!(search(&db, &req).unwrap()["hits"], json!([]));
    req.query = "\" OR * NOT (".into();
    assert_eq!(search(&db, &req).unwrap()["hits"], json!([]));
    req = request();
    req.person = "person:2".into();
    assert_eq!(search(&db, &req).unwrap()["hits"][0]["reason"], "person");
    req.category = "testimony".into();
    assert_eq!(
        search(&db, &req).unwrap()["hits"].as_array().unwrap().len(),
        1
    );
    req = request();
    req.book = "JOS".into();
    req.chapter = Some(1);
    req.verse = Some("9".into());
    assert_eq!(
        search(&db, &req).unwrap()["hits"].as_array().unwrap().len(),
        1
    );
    req.verse = Some("8".into());
    assert_eq!(search(&db, &req).unwrap()["hits"], json!([]));
    req.verse = Some("9a".into());
    assert_eq!(search(&db, &req).unwrap()["hits"], json!([]));
    let page = context(&db, "revision:1", "context:1", 0).unwrap();
    assert_eq!(page["cues"].as_array().unwrap().len(), 3);
    assert_eq!(page["occurrences"].as_array().unwrap().len(), 2);
    assert!(page.get("themes").is_none());
    let foreign_keys: i64 = db
        .query_row("SELECT count(*) FROM pragma_foreign_key_check", [], |r| {
            r.get(0)
        })
        .unwrap();
    assert_eq!(foreign_keys, 0);
}

#[test]
fn removes_legacy_topics_without_losing_search_references_or_feedback() {
    let (root, pilot) = fixture();
    write_pilot(root.path(), pilot);
    let mut db = Connection::open_in_memory().unwrap();
    db.pragma_update(None, "foreign_keys", true).unwrap();
    db.execute_batch(include_str!("../migrations/0001_reader.sql"))
        .unwrap();
    db.execute_batch(include_str!("../migrations/0003_published_editions.sql"))
        .unwrap();
    db.execute_batch(include_str!("../migrations/0004_material_consultation.sql"))
        .unwrap();
    db.pragma_update(None, "user_version", 4).unwrap();
    install(&mut db, root.path()).unwrap();
    feedback(&db, "revision:1", "target:1", Some("approved")).unwrap();
    db.execute(
        "INSERT INTO material_theme VALUES ('revision:1','legacy:topic','{}')",
        [],
    )
    .unwrap();
    db.execute("INSERT INTO material_theme_link VALUES ('revision:1','legacy:link','legacy:topic','context','context:1','{}')", []).unwrap();
    db.execute(
        "UPDATE material_metadata_search SET themes='classificacaoobsoleta'",
        [],
    )
    .unwrap();
    let mut req = request();
    req.query = "classificacaoobsoleta".into();
    let before: i64 = db.query_row("SELECT count(*) FROM material_metadata_search WHERE material_metadata_search MATCH 'classificacaoobsoleta'", [], |r| r.get(0)).unwrap();
    assert_eq!(before, 1);
    crate::reader::migrate(&mut db).unwrap();
    crate::reader::migrate(&mut db).unwrap();
    assert_eq!(search(&db, &req).unwrap()["hits"], json!([]));
    req.query = "coragem".into();
    assert_eq!(
        search(&db, &req).unwrap()["hits"].as_array().unwrap().len(),
        1
    );
    req.query = "sintético".into();
    assert_eq!(search(&db, &req).unwrap()["hits"][0]["reason"], "metadata");
    let page = context(&db, "revision:1", "context:1", 0).unwrap();
    assert_eq!(page["occurrences"].as_array().unwrap().len(), 2);
    assert_eq!(page["feedback"][0]["value"], "approved");
    assert_eq!(catalog(&db).unwrap()["people"][0]["count"], 1);
    let remaining: i64 = db.query_row("SELECT count(*) FROM sqlite_master WHERE name IN ('material_theme','material_theme_link')", [], |r| r.get(0)).unwrap();
    assert_eq!(remaining, 0);
}

#[test]
fn rejects_topic_fields_and_previous_consultation_format() {
    let (root, mut pilot) = fixture();
    let mut db = database();
    pilot["themes"] = json!([]);
    write_pilot(root.path(), pilot.clone());
    assert!(install(&mut db, root.path()).is_err());
    pilot.as_object_mut().unwrap().remove("themes");
    pilot["schema_version"] = json!(1);
    write_pilot(root.path(), pilot);
    assert!(install(&mut db, root.path()).is_err());
    assert_eq!(catalog(&db).unwrap()["materials"], json!([]));
}

#[test]
fn timeline_recalculates_on_seek_preserving_repetitions_and_gaps() {
    let (root, pilot) = fixture();
    write_pilot(root.path(), pilot);
    let mut db = database();
    install(&mut db, root.path()).unwrap();
    let first = timeline(&db, "revision:1", 1000).unwrap();
    assert_eq!(first["current"][0]["id"], "occ:1");
    assert_eq!(first["next"][0]["id"], "occ:2");
    let second = timeline(&db, "revision:1", 5500).unwrap();
    assert_eq!(second["current"][0]["id"], "occ:2");
    assert_eq!(second["next"], json!([]));
    let gap = timeline(&db, "revision:1", 4500).unwrap();
    assert_eq!(gap["current"], json!([]));
    assert_eq!(gap["cues"], json!([]));
    assert_eq!(timeline(&db, "revision:1", 1000).unwrap(), first);
}

#[test]
fn feedback_survives_reinstall_and_reprocessing_without_approving_changed_evidence() {
    let (root, mut pilot) = fixture();
    write_pilot(root.path(), pilot.clone());
    let mut db = database();
    install(&mut db, root.path()).unwrap();
    feedback(&db, "revision:1", "target:1", Some("approved")).unwrap();
    install(&mut db, root.path()).unwrap();
    assert_eq!(
        context(&db, "revision:1", "context:1", 0).unwrap()["feedback"][0]["value"],
        "approved"
    );
    pilot["revision_id"] = json!("revision:2");
    pilot["processing"]["id"] = json!("processing:2");
    write_pilot(root.path(), pilot.clone());
    install(&mut db, root.path()).unwrap();
    assert_eq!(
        context(&db, "revision:2", "context:1", 0).unwrap()["feedback"][0]["value"],
        "approved"
    );
    pilot["revision_id"] = json!("revision:3");
    pilot["marks"][0]["selector"] = json!([2, 2]);
    write_pilot(root.path(), pilot);
    install(&mut db, root.path()).unwrap();
    assert_eq!(
        context(&db, "revision:3", "context:1", 0).unwrap()["feedback"][0]["value"],
        Value::Null
    );
    feedback(&db, "revision:1", "target:1", None).unwrap();
    assert_eq!(
        context(&db, "revision:2", "context:1", 0).unwrap()["feedback"][0]["value"],
        Value::Null
    );
}

#[test]
fn catalog_identifies_current_materials_and_context_lookup_stays_in_the_selected_revision() {
    let (root, mut pilot) = fixture();
    let mut db = database();
    write_pilot(root.path(), pilot.clone());
    install(&mut db, root.path()).unwrap();

    pilot["revision_id"] = json!("revision:2");
    pilot["source"]["title"] = json!("Título atual com outra ordenação");
    pilot["contexts"][0]["title"] = json!("Contexto atual");
    write_pilot(root.path(), pilot.clone());
    install(&mut db, root.path()).unwrap();

    pilot["revision_id"] = json!("revision:other");
    pilot["source"]["material_id"] = json!("synthetic:other");
    pilot["contexts"][0]["title"] = json!("Contexto de outra fonte");
    for link in pilot["person_material_links"].as_array_mut().unwrap() {
        link["material_id"] = json!("synthetic:other");
    }
    write_pilot(root.path(), pilot);
    install(&mut db, root.path()).unwrap();

    let catalog = catalog(&db).unwrap();
    let materials = catalog["materials"].as_array().unwrap();
    assert_eq!(materials.len(), 3);
    let current: HashSet<_> = materials
        .iter()
        .filter(|item| item["active"] == true)
        .map(|item| item["revision"].as_str().unwrap())
        .collect();
    assert_eq!(current, HashSet::from(["revision:2", "revision:other"]));

    for (revision, title) in [
        ("revision:2", "Contexto atual"),
        ("revision:1", "Contexto contínuo"),
    ] {
        let req = Search {
            revision: revision.into(),
            ..Search::default()
        };
        let results = search(&db, &req).unwrap();
        let hits = results["hits"].as_array().unwrap();
        assert_eq!(hits.len(), 1);
        assert_eq!(hits[0]["context"]["title"], title);
        assert_eq!(hits[0]["material_id"], "synthetic:material");
    }
}

#[test]
fn corruption_and_invalid_dependencies_do_not_replace_previous_library() {
    let (root, mut pilot) = fixture();
    write_pilot(root.path(), pilot.clone());
    let mut db = database();
    install(&mut db, root.path()).unwrap();
    pilot["revision_id"] = json!("revision:2");
    pilot["marks"][0]["context_id"] = json!("absent");
    write_pilot(root.path(), pilot);
    assert!(install(&mut db, root.path()).is_err());
    assert_eq!(
        catalog(&db).unwrap()["materials"][0]["revision"],
        "revision:1"
    );
    fs::write(root.path().join("readable.vtt"), "alterado").unwrap();
    assert!(install(&mut db, root.path()).is_err());
    assert_eq!(
        catalog(&db).unwrap()["materials"].as_array().unwrap().len(),
        1
    );
}

#[test]
fn concurrent_installations_preserve_a_single_revision_without_errors() {
    use std::sync::atomic::{AtomicUsize, Ordering};
    use std::time::{Duration, Instant};
    static WAITING: AtomicUsize = AtomicUsize::new(0);
    fn wait_for_writer(attempt: i32) -> bool {
        if attempt == 0 {
            WAITING.fetch_add(1, Ordering::SeqCst);
        }
        std::thread::sleep(Duration::from_millis(1));
        attempt < 5_000
    }
    let (root, pilot) = fixture();
    write_pilot(root.path(), pilot);
    let storage = tempfile::tempdir().unwrap();
    let path = storage.path().join("library.sqlite3");
    let mut owner = Connection::open(&path).unwrap();
    crate::reader::migrate(&mut owner).unwrap();
    let lock = owner
        .transaction_with_behavior(rusqlite::TransactionBehavior::Immediate)
        .unwrap();
    let workers: Vec<_> = (0..2)
        .map(|_| {
            let path = path.clone();
            let root = root.path().to_path_buf();
            std::thread::spawn(move || {
                let mut db = Connection::open(path).unwrap();
                db.pragma_update(None, "foreign_keys", true).unwrap();
                db.busy_handler(Some(wait_for_writer)).unwrap();
                install(&mut db, &root).map_err(|error| error.to_string())
            })
        })
        .collect();
    let deadline = Instant::now() + Duration::from_secs(5);
    while WAITING.load(Ordering::SeqCst) < 2 && Instant::now() < deadline {
        std::thread::sleep(Duration::from_millis(1));
    }
    let waiting = WAITING.load(Ordering::SeqCst);
    lock.commit().unwrap();
    let results: Vec<_> = workers.into_iter().map(|w| w.join().unwrap()).collect();
    assert_eq!(waiting, 2, "Ambas as conexões devem disputar a escrita");
    assert!(results.iter().all(Result::is_ok), "{results:?}");
    assert_eq!(
        catalog(&owner).unwrap()["materials"]
            .as_array()
            .unwrap()
            .len(),
        1
    );
    assert_eq!(
        owner
            .query_row("SELECT count(*) FROM material_cue", [], |r| r
                .get::<_, i64>(0))
            .unwrap(),
        3
    );
}
