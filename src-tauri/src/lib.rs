#[cfg(target_os = "android")]
mod android;
mod clips;
mod extraction;
#[cfg(test)]
mod materials;
mod media_stream;
mod package;
mod reader;
mod sermon_rag;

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

#[cfg_attr(mobile, tauri::mobile_entry_point)]
pub fn run() {
    let builder = tauri::Builder::default();
    #[cfg(target_os = "android")]
    let builder = builder.plugin(
        tauri::plugin::Builder::<tauri::Wry>::new("native-access")
            .setup(|app, api| {
                let handle =
                    api.register_android_plugin("org.thebiblesystem.app", "NativeAccessPlugin")?;
                app.manage(android::NativeAccess(handle));
                app.manage(android::RuntimeEnvironment::default());
                Ok(())
            })
            .build(),
    );
    builder
        .plugin(tauri_plugin_dialog::init())
        .setup(|app| {
            app.manage(clips::Folders::default());
            app.manage(extraction::Sessions::default());
            app.manage(sermon_rag::Sessions::default());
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
            clips::clip_show_exports,
            clips::clip_open,
            clips::clip_open_indexed_video,
            clips::clip_cancel_open,
            clips::clip_captions,
            clips::clip_frame,
            clips::clip_outro,
            clips::clip_render,
            clips::clip_cancel,
            clips::clip_close,
            extraction::extraction_open,
            extraction::extraction_request,
            extraction::extraction_close,
            extraction::extraction_folder_label,
            extraction::extraction_pick_folder,
            sermon_rag::rag_open,
            sermon_rag::rag_request,
            sermon_rag::rag_close,
            sermon_rag::rag_pick_folder
        ])
        .build(tauri::generate_context!())
        .expect("Não foi possível iniciar The Bible System")
        .run(|app, event| {
            if matches!(event, tauri::RunEvent::Exit) {
                extraction::close_all(app);
                sermon_rag::close_all(app);
            }
        });
}
