use std::{collections::HashSet, fs, path::Path};

use rusqlite::{params, Connection, OptionalExtension};
use serde::{Deserialize, Serialize};
use serde_json::{json, Value};
use sha2::{Digest, Sha256};

use crate::package::PackageResult;

#[derive(Clone, Deserialize, Serialize)]
pub struct Cue {
    pub start_ms: i64,
    pub end_ms: i64,
    pub text: String,
}

#[derive(Clone, Deserialize, Serialize)]
pub struct Context {
    pub id: String,
    pub selector: [u32; 2],
    pub title: String,
    pub summary: String,
    pub categories: Vec<String>,
    pub resumes_context_id: Option<String>,
}

#[derive(Clone, Deserialize, Serialize)]
pub struct Mark {
    pub id: String,
    pub context_id: String,
    pub selector: [u32; 2],
    pub kind: String,
    pub title: String,
}

#[derive(Clone, Deserialize, Serialize)]
pub struct Position {
    pub chapter: u32,
    pub verse: Option<String>,
}

#[derive(Clone, Deserialize, Serialize)]
pub struct Target {
    pub id: String,
    pub scope: String,
    pub book_id: String,
    pub start: Option<Position>,
    pub end: Option<Position>,
    pub address_origin: String,
    pub certainty: String,
    pub versification_id: Option<String>,
    pub quoted_edition_id: Option<String>,
}

#[derive(Clone, Deserialize, Serialize)]
pub struct Occurrence {
    pub id: String,
    pub mark_id: String,
    pub relation_kind: String,
    pub role: String,
    pub spoken_reference: Option<String>,
    pub target_mode: String,
    pub targets: Vec<Target>,
    pub rationale: String,
    pub review_status: String,
}

#[derive(Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
struct Source {
    material_id: String,
    material_version_id: String,
    title: String,
    url: String,
    transcript_path: String,
    transcript_sha256: String,
    raw_path: String,
    raw_sha256: String,
    map_path: String,
    map_sha256: String,
    representation: String,
    manifest_sha256: String,
    language: String,
    generation: String,
    track_id: String,
    distribution_permission: String,
    media_alignment: String,
}

#[derive(Deserialize, Serialize)]
struct NamedEntity {
    id: String,
    name: String,
    aliases: Vec<String>,
    #[serde(default)]
    links: Vec<Value>,
}

#[derive(Deserialize)]
struct PersonLink {
    person_id: String,
    material_id: String,
    basis: String,
}

#[derive(Deserialize)]
struct Media {
    kind: String,
    path: String,
    sha256: String,
    size_bytes: i64,
    alignment: String,
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Pilot {
    format: String,
    schema_version: u32,
    revision_id: String,
    analysis_sha256: String,
    #[serde(rename = "processing")]
    _processing: Value,
    source: Source,
    contexts: Vec<Context>,
    marks: Vec<Mark>,
    occurrences: Vec<Occurrence>,
    cues: Vec<Cue>,
    people: Vec<NamedEntity>,
    person_material_links: Vec<PersonLink>,
    media: Vec<Media>,
    notes: Vec<String>,
}

fn digest(bytes: &[u8]) -> String {
    format!("{:x}", Sha256::digest(bytes))
}

fn checked_file(root: &Path, name: &str, expected: &str) -> PackageResult<Vec<u8>> {
    let file = root.join(name).canonicalize()?;
    if !file.starts_with(root) || fs::metadata(&file)?.len() > 12 * 1024 * 1024 {
        return Err("Arquivo textual fora dos limites do piloto".into());
    }
    let bytes = fs::read(file)?;
    if digest(&bytes) != expected {
        return Err("Arquivo do piloto foi alterado após a preparação".into());
    }
    Ok(bytes)
}

fn selector(value: [u32; 2], total: usize) -> PackageResult<()> {
    if value[0] == 0 || value[1] < value[0] || value[1] as usize > total {
        return Err("Seletor fora da transcrição".into());
    }
    Ok(())
}

fn unique<'a>(ids: impl Iterator<Item = &'a str>) -> PackageResult<()> {
    let mut set = HashSet::new();
    for id in ids {
        if id.is_empty() || id.len() > 400 || !set.insert(id) {
            return Err("Identidade vazia ou repetida no piloto".into());
        }
    }
    Ok(())
}

fn validate(pilot: &Pilot) -> PackageResult<()> {
    if pilot.format != "tbs.local-consultation"
        || pilot.schema_version != 2
        || pilot.cues.is_empty()
        || pilot.cues.len() > 100_000
        || pilot.contexts.is_empty()
        || pilot.revision_id.is_empty()
    {
        return Err("Formato ou volume incompatível com o piloto local".into());
    }
    unique(
        pilot
            .contexts
            .iter()
            .map(|x| x.id.as_str())
            .chain(pilot.marks.iter().map(|x| x.id.as_str()))
            .chain(pilot.occurrences.iter().map(|x| x.id.as_str()))
            .chain(
                pilot
                    .occurrences
                    .iter()
                    .flat_map(|x| x.targets.iter().map(|t| t.id.as_str())),
            )
            .chain(pilot.people.iter().map(|x| x.id.as_str())),
    )?;
    let mut last = 0;
    for cue in &pilot.cues {
        if cue.start_ms < last || cue.end_ms <= cue.start_ms || cue.text.len() > 50_000 {
            return Err("Cue temporal inválido".into());
        }
        last = cue.start_ms;
    }
    let mut coverage = vec![false; pilot.cues.len()];
    for context in &pilot.contexts {
        selector(context.selector, pilot.cues.len())?;
        for index in context.selector[0]..=context.selector[1] {
            coverage[index as usize - 1] = true;
        }
        let mut seen = HashSet::from([context.id.as_str()]);
        let mut previous = context.resumes_context_id.as_deref();
        while let Some(id) = previous {
            if !seen.insert(id) {
                return Err("Retomada de contexto cíclica".into());
            }
            previous = pilot
                .contexts
                .iter()
                .find(|c| c.id == id)
                .ok_or("Retomada de contexto ausente")?
                .resumes_context_id
                .as_deref();
        }
    }
    if coverage.contains(&false) {
        return Err("Transcrição com contexto ausente".into());
    }
    for mark in &pilot.marks {
        selector(mark.selector, pilot.cues.len())?;
        let context = pilot
            .contexts
            .iter()
            .find(|c| c.id == mark.context_id)
            .ok_or("Contexto ausente")?;
        if mark.selector[0] < context.selector[0] || mark.selector[1] > context.selector[1] {
            return Err("Marcação fora do contexto".into());
        }
    }
    for occurrence in &pilot.occurrences {
        if !pilot.marks.iter().any(|m| m.id == occurrence.mark_id)
            || occurrence.targets.is_empty()
            || occurrence.review_status != "suggested"
            || !["single", "components", "alternatives"].contains(&occurrence.target_mode.as_str())
            || (occurrence.target_mode == "single") != (occurrence.targets.len() == 1)
        {
            return Err("Ocorrência inválida".into());
        }
        for target in &occurrence.targets {
            if target.book_id.len() != 3
                || !["identified", "candidate"].contains(&target.certainty.as_str())
                || (occurrence.target_mode == "alternatives" && target.certainty != "candidate")
            {
                return Err("Alvo bíblico inválido".into());
            }
            match (&target.start, &target.end, target.scope.as_str()) {
                (None, None, "book") => {}
                (Some(a), Some(b), "chapter" | "verse_range")
                    if a.chapter > 0 && b.chapter >= a.chapter =>
                {
                    if (target.scope == "verse_range" && (a.verse.is_none() || b.verse.is_none()))
                        || (target.scope == "chapter" && (a.verse.is_some() || b.verse.is_some()))
                    {
                        return Err("Coordenadas bíblicas incompatíveis".into());
                    }
                }
                _ => return Err("Coordenadas bíblicas inválidas".into()),
            }
        }
    }
    for link in &pilot.person_material_links {
        if link.material_id != pilot.source.material_id
            || !pilot.people.iter().any(|p| p.id == link.person_id)
            || !["user_metadata", "source_metadata"].contains(&link.basis.as_str())
        {
            return Err("Associação de professor sem metadado conhecido".into());
        }
    }
    Ok(())
}

/// Instala somente o artefato local preparado; a importação geral permanece na T10.
pub fn install(db: &mut Connection, root: &Path) -> PackageResult<()> {
    let root = root.canonicalize()?;
    let input = root.join("consultation.json");
    if fs::metadata(&input)?.len() > 12 * 1024 * 1024 {
        return Err("Piloto excede o limite textual".into());
    }
    let bytes = fs::read(input)?;
    let pilot: Pilot = serde_json::from_slice(&bytes)?;
    validate(&pilot)?;
    let analysis = checked_file(&root, "categorization.json", &pilot.analysis_sha256)?;
    let original: Value = serde_json::from_slice(&analysis)?;
    let normalized: Value = serde_json::from_slice(&bytes)?;
    if original["format"] != "tbs.transcript-categorization" || original["schema_version"] != 2 {
        return Err("Categorização incompatível; gere a saída pelo contrato v2.".into());
    }
    for key in [
        "source",
        "processing",
        "contexts",
        "marks",
        "occurrences",
        "people",
        "person_material_links",
    ] {
        if normalized.get(key) != original.get(key) {
            return Err("Os dados de consulta divergem da categorização validada".into());
        }
    }
    checked_file(
        &root,
        &pilot.source.transcript_path,
        &pilot.source.transcript_sha256,
    )?;
    checked_file(&root, &pilot.source.raw_path, &pilot.source.raw_sha256)?;
    checked_file(&root, &pilot.source.map_path, &pilot.source.map_sha256)?;
    checked_file(&root, "manifest.json", &pilot.source.manifest_sha256)?;
    // O texto normalizado deve continuar sendo exatamente o VTT referenciado.
    let vtt = fs::read_to_string(root.join(&pilot.source.transcript_path))?;
    let parsed = parse_vtt(&vtt)?;
    if serde_json::to_value(&parsed)? != serde_json::to_value(&pilot.cues)? {
        return Err("Os cues normalizados divergem do VTT".into());
    }
    // Serializa a decisão de idempotência com a escrita, inclusive entre painéis.
    let tx = db.transaction_with_behavior(rusqlite::TransactionBehavior::Immediate)?;
    let existing: Option<String> = tx
        .query_row(
            "SELECT analysis_hash FROM material_revision WHERE id=?1",
            [&pilot.revision_id],
            |r| r.get(0),
        )
        .optional()?;
    if let Some(hash) = existing {
        if hash != digest(&bytes) {
            return Err("Conflito de identidade da revisão local".into());
        }
        return Ok(());
    }
    let mut stored_source = normalized["source"].clone();
    stored_source
        .as_object_mut()
        .ok_or("Fonte inválida")?
        .insert("processing".into(), normalized["processing"].clone());
    tx.execute(
        "UPDATE material_revision SET active=0 WHERE material_id=?1",
        [&pilot.source.material_id],
    )?;
    tx.execute(
        "INSERT INTO material_revision VALUES (?1,?2,?3,?4,?5,?6,?7,?8,?9,1)",
        params![
            pilot.revision_id,
            pilot.source.material_id,
            pilot.source.title,
            pilot.source.url,
            pilot.source.transcript_sha256,
            digest(&bytes),
            serde_json::to_string(&stored_source)?,
            serde_json::to_string(&pilot.notes)?,
            root.to_string_lossy()
        ],
    )?;
    for (index, cue) in pilot.cues.iter().enumerate() {
        tx.execute(
            "INSERT INTO material_cue VALUES (?1,?2,?3,?4,?5)",
            params![
                pilot.revision_id,
                i64::try_from(index + 1)?,
                cue.start_ms,
                cue.end_ms,
                cue.text
            ],
        )?;
        tx.execute(
            "INSERT INTO material_search(revision,cue,text) VALUES (?1,?2,?3)",
            params![pilot.revision_id, i64::try_from(index + 1)?, cue.text],
        )?;
    }
    for c in &pilot.contexts {
        tx.execute(
            "INSERT INTO material_context VALUES (?1,?2,?3,?4,?5)",
            params![
                pilot.revision_id,
                c.id,
                c.selector[0],
                c.selector[1],
                serde_json::to_string(c)?
            ],
        )?;
        let people = pilot
            .people
            .iter()
            .filter(|p| {
                pilot
                    .person_material_links
                    .iter()
                    .any(|l| l.person_id == p.id)
            })
            .flat_map(|p| {
                std::iter::once(p.name.as_str()).chain(p.aliases.iter().map(String::as_str))
            })
            .collect::<Vec<_>>()
            .join(" ");
        tx.execute("INSERT INTO material_metadata_search(revision,context_id,title,people,summary) VALUES (?1,?2,?3,?4,?5)",params![pilot.revision_id,c.id,format!("{} {}",pilot.source.title,c.title),people,c.summary])?;
    }
    for m in &pilot.marks {
        tx.execute(
            "INSERT INTO material_mark VALUES (?1,?2,?3,?4,?5,?6)",
            params![
                pilot.revision_id,
                m.id,
                m.context_id,
                m.selector[0],
                m.selector[1],
                serde_json::to_string(m)?
            ],
        )?;
    }
    for o in &pilot.occurrences {
        let mark = pilot
            .marks
            .iter()
            .find(|m| m.id == o.mark_id)
            .ok_or("Marcação ausente")?;
        tx.execute(
            "INSERT INTO material_occurrence VALUES (?1,?2,?3,?4)",
            params![
                pilot.revision_id,
                o.id,
                o.mark_id,
                serde_json::to_string(o)?
            ],
        )?;
        for t in &o.targets {
            let fingerprint = digest(
                serde_json::to_string(&json!([
                    pilot.source.material_id,
                    pilot.source.material_version_id,
                    pilot.source.track_id,
                    pilot.source.transcript_sha256,
                    mark.selector,
                    o.relation_kind,
                    o.target_mode,
                    t
                ]))?
                .as_bytes(),
            );
            tx.execute(
                "INSERT INTO material_target VALUES (?1,?2,?3,?4,?5,?6,?7,?8,?9,?10)",
                params![
                    pilot.revision_id,
                    t.id,
                    o.id,
                    t.book_id,
                    t.start.as_ref().map(|p| p.chapter),
                    t.end.as_ref().map(|p| p.chapter),
                    t.start.as_ref().and_then(|p| p.verse.as_deref()),
                    t.end.as_ref().and_then(|p| p.verse.as_deref()),
                    fingerprint,
                    serde_json::to_string(t)?
                ],
            )?;
        }
    }
    for p in &pilot.people {
        if pilot
            .person_material_links
            .iter()
            .any(|l| l.person_id == p.id)
        {
            tx.execute(
                "INSERT INTO material_person VALUES (?1,?2,?3)",
                params![pilot.revision_id, p.id, serde_json::to_string(p)?],
            )?;
        }
    }
    for media in &pilot.media {
        if media.alignment != "unverified"
            || !["audio", "video"].contains(&media.kind.as_str())
            || media.sha256.len() != 64
        {
            return Err("Metadados de mídia incompatíveis".into());
        }
        tx.execute(
            "INSERT INTO material_media VALUES (?1,?2,?3,?4,?5)",
            params![
                pilot.revision_id,
                media.kind,
                media.path,
                media.sha256,
                media.size_bytes
            ],
        )?;
    }
    tx.commit()?;
    Ok(())
}

fn parse_vtt(text: &str) -> PackageResult<Vec<Cue>> {
    fn time(text: &str) -> PackageResult<i64> {
        let parts: Vec<_> = text.split([':', '.']).collect();
        if parts.len() != 4 {
            return Err("Tempo VTT inválido".into());
        }
        let h: i64 = parts[0].parse()?;
        let m: i64 = parts[1].parse()?;
        let s: i64 = parts[2].parse()?;
        let ms: i64 = parts[3].parse()?;
        if m >= 60 || s >= 60 || ms >= 1000 {
            return Err("Tempo VTT inválido".into());
        }
        Ok(((h * 60 + m) * 60 + s) * 1000 + ms)
    }
    if !text.trim_start_matches('\u{feff}').starts_with("WEBVTT") {
        return Err("Fonte não é VTT".into());
    }
    let mut cues = Vec::new();
    let normalized = text.replace("\r\n", "\n");
    for block in normalized
        .trim()
        .split("\n\n")
        .filter(|b| b.contains(" --> "))
    {
        let lines: Vec<_> = block.lines().collect();
        let index = lines
            .iter()
            .position(|l| l.contains(" --> "))
            .ok_or("Cue inválido")?;
        let stamps: Vec<_> = lines[index].split_whitespace().collect();
        if stamps.len() < 3 {
            return Err("Cue inválido".into());
        }
        cues.push(Cue {
            start_ms: time(stamps[0])?,
            end_ms: time(stamps[2])?,
            text: lines[index + 1..].join("\n"),
        });
    }
    Ok(cues)
}

fn values(db: &Connection, sql: &str, args: impl rusqlite::Params) -> PackageResult<Vec<Value>> {
    let mut statement = db.prepare(sql)?;
    let strings = statement
        .query_map(args, |r| r.get::<_, String>(0))?
        .collect::<Result<Vec<_>, _>>()?;
    strings
        .iter()
        .map(|s| Ok(serde_json::from_str(s)?))
        .collect()
}

pub fn catalog(db: &Connection) -> PackageResult<Value> {
    let materials=values(db,"SELECT json_object('revision',id,'id',material_id,'title',title,'url',source_url,'notes',json(notes_json),'source',json(source_json),'media',json((SELECT json_group_array(json_object('kind',kind,'size_bytes',size_bytes)) FROM material_media WHERE revision=material_revision.id))) FROM material_revision ORDER BY title,active DESC,id",[])?;
    let people=values(db,"SELECT json_object('id',p.id,'name',json_extract(p.data,'$.name'),'links',json_extract(p.data,'$.links'),'count',count(DISTINCT r.material_id)) FROM material_person p JOIN material_revision r ON r.id=p.revision AND r.active=1 GROUP BY p.id ORDER BY json_extract(p.data,'$.name')",[])?;
    let books=values(db,"SELECT json_object('id',code,'name',min(title)) FROM book GROUP BY code ORDER BY min(ordinal)",[])?;
    Ok(json!({"materials":materials,"people":people,"books":books}))
}

#[derive(Default, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Search {
    pub query: String,
    pub person: String,
    pub book: String,
    pub chapter: Option<u32>,
    pub verse: Option<String>,
    pub category: String,
    pub page: u32,
    pub revision: String,
}

pub fn search(db: &Connection, request: &Search) -> PackageResult<Value> {
    if request.query.len() > 300 || request.page > 10_000 {
        return Err("Pesquisa excede os limites".into());
    }
    let mut terms = request
        .query
        .split_whitespace()
        .map(|s| format!("\"{}\"", s.replace('"', "\"\"")))
        .collect::<Vec<_>>()
        .join(" AND ");
    if terms.is_empty() {
        terms = "\"\"".into();
    }
    // MATCH recebe termos literais e parâmetros; SQL/operadores do usuário não são executados.
    let sql = include_str!("queries/search_materials.sql");
    let mut hits = values(
        db,
        sql,
        params![
            terms,
            request.person,
            request.book,
            request.chapter,
            request.verse,
            request.category,
            request.query,
            request.page * 20,
            request.revision
        ],
    )?;
    let has_more = hits.len() > 20;
    hits.truncate(20);
    Ok(json!({"hits":hits,"has_more":has_more}))
}

pub fn context(db: &Connection, revision: &str, id: &str, page: u32) -> PackageResult<Value> {
    if page > 10_000 {
        return Err("Página fora do limite".into());
    }
    let contexts = values(
        db,
        "SELECT data FROM material_context WHERE revision=?1 AND id=?2",
        params![revision, id],
    )?;
    let c: Context = serde_json::from_value(
        contexts
            .into_iter()
            .next()
            .ok_or("Contexto não encontrado")?,
    )?;
    let cues=values(db,"SELECT json_object('ordinal',ordinal,'start_ms',start_ms,'end_ms',end_ms,'text',text) FROM material_cue WHERE revision=?1 AND ordinal BETWEEN ?2 AND ?3 ORDER BY ordinal LIMIT 80 OFFSET ?4",params![revision,c.selector[0],c.selector[1],page*80])?;
    let marks=values(db,"SELECT json_set(m.data,'$.start_ms',s.start_ms,'$.end_ms',e.end_ms) FROM material_mark m JOIN material_cue s ON s.revision=m.revision AND s.ordinal=m.first_cue JOIN material_cue e ON e.revision=m.revision AND e.ordinal=m.last_cue WHERE m.revision=?1 AND m.context_id=?2 ORDER BY s.start_ms,m.id",params![revision,id])?;
    let occurrences=values(db,"SELECT o.data FROM material_occurrence o JOIN material_mark m ON m.revision=o.revision AND m.id=o.mark_id WHERE m.revision=?1 AND m.context_id=?2 ORDER BY m.first_cue,o.id",params![revision,id])?;
    let feedback=values(db,"SELECT json_object('id',t.id,'value',f.value) FROM material_target t JOIN material_occurrence o ON o.revision=t.revision AND o.id=t.occurrence_id JOIN material_mark m ON m.revision=o.revision AND m.id=o.mark_id LEFT JOIN material_feedback f ON f.fingerprint=t.fingerprint WHERE t.revision=?1 AND m.context_id=?2",params![revision,id])?;
    Ok(
        json!({"context":c,"cues":cues,"marks":marks,"occurrences":occurrences,"feedback":feedback,"has_more":c.selector[1]-c.selector[0]+1>(page+1)*80}),
    )
}

pub fn timeline(db: &Connection, revision: &str, time: i64) -> PackageResult<Value> {
    if time < 0 {
        return Err("Posição temporal inválida".into());
    }
    let cues=values(db,"SELECT json_object('ordinal',ordinal,'start_ms',start_ms,'end_ms',end_ms,'text',text) FROM material_cue WHERE revision=?1 AND start_ms<=?2 AND end_ms>?2 ORDER BY ordinal LIMIT 30",params![revision,time])?;
    let current=values(db,"SELECT json_set(o.data,'$.start_ms',s.start_ms,'$.end_ms',e.end_ms,'$.context_id',m.context_id) FROM material_occurrence o JOIN material_mark m ON m.revision=o.revision AND m.id=o.mark_id JOIN material_cue s ON s.revision=m.revision AND s.ordinal=m.first_cue JOIN material_cue e ON e.revision=m.revision AND e.ordinal=m.last_cue WHERE o.revision=?1 AND s.start_ms<=?2 AND e.end_ms>?2 ORDER BY s.start_ms,o.id LIMIT 100",params![revision,time])?;
    let next=values(db,"SELECT json_set(o.data,'$.start_ms',s.start_ms,'$.end_ms',e.end_ms,'$.context_id',m.context_id) FROM material_occurrence o JOIN material_mark m ON m.revision=o.revision AND m.id=o.mark_id JOIN material_cue s ON s.revision=m.revision AND s.ordinal=m.first_cue JOIN material_cue e ON e.revision=m.revision AND e.ordinal=m.last_cue WHERE o.revision=?1 AND s.start_ms>?2 ORDER BY s.start_ms,o.id LIMIT 8",params![revision,time])?;
    Ok(json!({"cues":cues,"current":current,"next":next}))
}

pub fn feedback(
    db: &Connection,
    revision: &str,
    target: &str,
    value: Option<&str>,
) -> PackageResult<()> {
    if value.is_some_and(|v| !["approved", "incorrect"].contains(&v)) {
        return Err("Avaliação pessoal inválida".into());
    }
    let fingerprint: String = db.query_row(
        "SELECT fingerprint FROM material_target WHERE revision=?1 AND id=?2",
        params![revision, target],
        |r| r.get(0),
    )?;
    if let Some(value) = value {
        db.execute("INSERT INTO material_feedback(fingerprint,value) VALUES (?1,?2) ON CONFLICT(fingerprint) DO UPDATE SET value=excluded.value, updated_at=CURRENT_TIMESTAMP",params![fingerprint,value])?;
    } else {
        db.execute(
            "DELETE FROM material_feedback WHERE fingerprint=?1",
            [fingerprint],
        )?;
    }
    Ok(())
}

pub fn media(db: &Connection, revision: &str, kind: &str) -> PackageResult<String> {
    let (path, hash, size): (String, String, i64) = db.query_row(
        "SELECT path,sha256,size_bytes FROM material_media WHERE revision=?1 AND kind=?2",
        params![revision, kind],
        |r| Ok((r.get(0)?, r.get(1)?, r.get(2)?)),
    )?;
    let file = Path::new(&path).canonicalize()?;
    if fs::metadata(&file)?.len() != u64::try_from(size)? {
        return Err("Mídia alterada ou indisponível".into());
    }
    // Hash em fluxo: não carregar a mídia inteira em memória.
    use std::io::Read;
    let mut input = fs::File::open(&file)?;
    let mut hasher = Sha256::new();
    let mut buffer = [0u8; 65536];
    loop {
        let count = input.read(&mut buffer)?;
        if count == 0 {
            break;
        }
        hasher.update(&buffer[..count]);
    }
    if format!("{:x}", hasher.finalize()) != hash {
        return Err("Mídia diverge do inventário local".into());
    }
    Ok(file.to_string_lossy().into_owned())
}

#[cfg(test)]
#[path = "materials_tests.rs"]
mod tests;
