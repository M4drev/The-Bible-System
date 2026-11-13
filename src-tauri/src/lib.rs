mod materials;
mod media_stream;
mod package;
mod reader;

use std::path::PathBuf;

use rusqlite::Connection;
use tauri::{Manager, State};

use package::PackageResult;
use reader::{Catalog, ChapterOption, ChapterResult, Library, Location, Preferences, SearchResult};

struct LibraryPath(PathBuf);

async fn in_background<T: Send + 'static>(
    message: &'static str,
    operation: impl FnOnce() -> PackageResult<T> + Send + 'static,
) -> Result<T, String> {
    tauri::async_runtime::spawn_blocking(move || {
        operation().map_err(|error| {
            eprintln!("{message}: {error}");
            message.to_owned()
        })
    })
    .await
    .map_err(|_| message.to_owned())?
}

async fn with_library<T: Send + 'static>(
    path: State<'_, LibraryPath>,
    message: &'static str,
    operation: impl FnOnce(&Connection) -> PackageResult<T> + Send + 'static,
) -> Result<T, String> {
    let path = path.0.clone();
    in_background(message, move || operation(&reader::connect(&path)?)).await
}

#[tauri::command]
async fn open_library(path: State<'_, LibraryPath>) -> Result<Library, String> {
    let path = path.0.clone();
    in_background(
        "Não foi possível preparar a biblioteca local. Tente novamente.",
        move || reader::initialize(&path),
    )
    .await
}

#[tauri::command]
async fn list_catalog(
    path: State<'_, LibraryPath>,
    snapshot: String,
    canon: Option<String>,
) -> Result<Catalog, String> {
    with_library(path, "Não foi possível carregar o catálogo.", move |db| {
        reader::catalog(db, &snapshot, canon.as_deref())
    })
    .await
}

#[tauri::command]
async fn list_chapters(
    path: State<'_, LibraryPath>,
    snapshot: String,
    canon: String,
    book_id: String,
) -> Result<Vec<ChapterOption>, String> {
    with_library(
        path,
        "Não foi possível carregar os capítulos.",
        move |db| reader::chapters(db, &snapshot, &canon, &book_id),
    )
    .await
}

#[tauri::command]
async fn read_chapter(
    path: State<'_, LibraryPath>,
    location: Location,
) -> Result<ChapterResult, String> {
    with_library(path, "Não foi possível carregar o capítulo.", move |db| {
        reader::chapter(db, &location)
    })
    .await
}

#[tauri::command]
async fn reference_exists(
    path: State<'_, LibraryPath>,
    location: Location,
    verse_labels: Vec<String>,
) -> Result<bool, String> {
    with_library(
        path,
        "Não foi possível conferir a referência.",
        move |db| reader::reference_exists(db, &location, &verse_labels),
    )
    .await
}

#[tauri::command]
async fn search_verses(
    path: State<'_, LibraryPath>,
    snapshot: String,
    canon: String,
    query: String,
    page: u32,
) -> Result<SearchResult, String> {
    with_library(
        path,
        "Não foi possível buscar no acervo local.",
        move |db| reader::search(db, &snapshot, &canon, &query, page),
    )
    .await
}

#[tauri::command]
async fn save_preferences(path: State<'_, LibraryPath>, value: Preferences) -> Result<(), String> {
    with_library(
        path,
        "Não foi possível salvar a retomada ou o tamanho da fonte.",
        move |db| reader::save_preferences(db, &value),
    )
    .await
}

#[tauri::command]
async fn open_material_library(path: State<'_, LibraryPath>) -> Result<serde_json::Value, String> {
    let path = path.0.clone();
    in_background(
        "Não foi possível preparar os materiais locais. Confira a pasta do piloto.",
        move || {
            reader::initialize(&path)?;
            let mut db = reader::connect(&path)?;
            if let Some(root) = std::env::var_os("TBS_MATERIAL_PILOT") {
                materials::install(&mut db, std::path::Path::new(&root))?;
            }
            materials::catalog(&db)
        },
    )
    .await
}

#[tauri::command]
async fn search_materials(
    path: State<'_, LibraryPath>,
    request: materials::Search,
) -> Result<serde_json::Value, String> {
    with_library(
        path,
        "Não foi possível pesquisar os materiais locais.",
        move |db| materials::search(db, &request),
    )
    .await
}

#[tauri::command]
async fn material_context(
    path: State<'_, LibraryPath>,
    revision: String,
    id: String,
    page: u32,
) -> Result<serde_json::Value, String> {
    with_library(
        path,
        "Não foi possível abrir o contexto da transcrição.",
        move |db| materials::context(db, &revision, &id, page),
    )
    .await
}

#[tauri::command]
async fn material_timeline(
    path: State<'_, LibraryPath>,
    revision: String,
    time: i64,
) -> Result<serde_json::Value, String> {
    with_library(
        path,
        "Não foi possível acompanhar a transcrição.",
        move |db| materials::timeline(db, &revision, time),
    )
    .await
}

#[tauri::command]
async fn save_material_feedback(
    path: State<'_, LibraryPath>,
    revision: String,
    target: String,
    value: Option<String>,
) -> Result<(), String> {
    with_library(
        path,
        "Não foi possível salvar sua conferência pessoal.",
        move |db| materials::feedback(db, &revision, &target, value.as_deref()),
    )
    .await
}

#[tauri::command]
async fn material_media(
    streams: State<'_, media_stream::MediaStreams>,
    path: State<'_, LibraryPath>,
    revision: String,
    kind: String,
) -> Result<String, String> {
    let file = with_library(
        path,
        "Mídia ausente ou alterada. Confira os arquivos locais.",
        move |db| materials::media(db, &revision, &kind),
    )
    .await?;
    streams.open(std::path::Path::new(&file)).map_err(|error| {
        eprintln!("Não foi possível abrir o transporte local: {error}");
        "Não foi possível abrir o player local.".to_owned()
    })
}

#[tauri::command]
fn close_material_media(
    streams: State<'_, media_stream::MediaStreams>,
    url: String,
) -> Result<(), String> {
    streams
        .close(&url)
        .map_err(|_| "Não foi possível encerrar o player local.".to_owned())
}

#[cfg_attr(mobile, tauri::mobile_entry_point)]
pub fn run() {
    tauri::Builder::default()
        .setup(|app| {
            app.manage(media_stream::MediaStreams::default());
            app.manage(LibraryPath(
                app.path().app_local_data_dir()?.join("library.sqlite3"),
            ));
            Ok(())
        })
        .invoke_handler(tauri::generate_handler![
            open_library,
            list_catalog,
            list_chapters,
            read_chapter,
            reference_exists,
            search_verses,
            save_preferences,
            open_material_library,
            search_materials,
            material_context,
            material_timeline,
            save_material_feedback,
            material_media,
            close_material_media
        ])
        .run(tauri::generate_context!())
        .expect("Não foi possível iniciar The Bible System");
}
