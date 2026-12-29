use crate::{extraction::python_command, media_stream::MediaStreams};
use serde::{Deserialize, Serialize};
use std::{
    collections::HashMap,
    fs,
    io::{BufRead, BufReader},
    path::{Path, PathBuf},
    process::{ChildStdin, Output, Stdio},
    sync::{
        atomic::{AtomicU64, Ordering},
        Arc, Mutex,
    },
};
use tauri::{ipc::Channel, Manager, State};
#[cfg(desktop)]
use tauri_plugin_dialog::DialogExt;

#[derive(Default)]
pub struct Folders {
    next: AtomicU64,
    open: Mutex<HashMap<u64, Arc<Folder>>>,
}
#[derive(Default)]
struct Files {
    videos: Vec<PathBuf>,
    audio: Vec<PathBuf>,
    tracks: Vec<PathBuf>,
}
struct Folder {
    root: PathBuf,
    video: Option<PathBuf>,
    audio: Option<PathBuf>,
    tracks: Vec<PathBuf>,
    urls: Vec<String>,
    job: Mutex<Option<RenderJob>>,
}
struct RenderJob {
    input: Option<ChildStdin>,
}
#[derive(Serialize)]
pub struct Material {
    id: u64,
    name: String,
    video: Option<String>,
    audio: Option<String>,
    tracks: Vec<String>,
    duration: u64,
    embedded_audio: bool,
    layout: Option<ClipLayout>,
    credits: Option<ClipCredits>,
}

#[derive(Deserialize, Serialize)]
struct ClipLayout {
    caption_bottom: u16,
    caption_size: u16,
    caption_margin: u16,
    video_width: u16,
    video_height: u16,
}

#[derive(Deserialize, Serialize)]
struct ClipCredits {
    title: String,
    has_thumbnail: bool,
}

#[derive(Deserialize, Serialize)]
#[serde(rename_all = "camelCase")]
pub struct ClipProgress {
    percent: u8,
    remaining_seconds: Option<u64>,
}

#[derive(Deserialize)]
#[serde(tag = "event", rename_all = "lowercase")]
enum RenderEvent {
    Progress(ClipProgress),
    Result { path: String },
}

fn scan(dir: &Path, files: &mut Files, budget: &mut usize, depth: usize) -> Result<(), String> {
    if depth > 12 {
        return Err("Escolha a pasta de um único material.".into());
    }
    for entry in fs::read_dir(dir).map_err(|_| "Não foi possível ler a pasta.")? {
        let entry = entry.map_err(|_| "Falha ao ler a pasta.")?;
        *budget = budget
            .checked_sub(1)
            .ok_or("Pasta muito grande. Escolha um único material.")?;
        let path = entry.path();
        let name = entry.file_name().to_string_lossy().to_lowercase();
        let kind = entry
            .file_type()
            .map_err(|_| "Falha ao identificar um arquivo.")?;
        if name.starts_with('.') || name == "cortes" || kind.is_symlink() {
            continue;
        }
        if kind.is_dir() {
            scan(&path, files, budget, depth + 1)?;
        } else if kind.is_file() {
            match name.rsplit('.').next().unwrap_or("") {
                "webm" if dir.ends_with("audio") => files.audio.push(path),
                "mp4" | "m4v" | "mov" | "mkv" | "webm" => files.videos.push(path),
                "mp3" | "m4a" | "opus" | "ogg" | "wav" | "flac" => files.audio.push(path),
                "vtt" => files.tracks.push(path),
                _ => {}
            }
        }
    }
    Ok(())
}
fn read_result<T: serde::de::DeserializeOwned>(output: Output) -> Result<T, String> {
    if !output.status.success() {
        let reason = String::from_utf8_lossy(&output.stderr);
        return Err(format!("Falha ao processar o material. {}", reason.trim()));
    }
    serde_json::from_slice(&output.stdout)
        .map_err(|_| "Resposta inválida do processador de mídia.".into())
}

impl Folders {
    fn get(&self, id: u64) -> Result<Arc<Folder>, String> {
        self.open
            .lock()
            .unwrap()
            .get(&id)
            .cloned()
            .ok_or("Abra a pasta novamente.".into())
    }
}

fn load(app: &tauri::AppHandle, root: PathBuf) -> Result<Material, String> {
    let root = root.canonicalize().map_err(|_| "Pasta indisponível.")?;
    let mut files = Files::default();
    scan(&root, &mut files, &mut 5000, 0)?;
    if files.videos.len() > 1 || files.audio.len() > 1 {
        return Err(
            "Há várias mídias na pasta. Escolha a pasta de uma única gravação ou revisão.".into(),
        );
    }
    let video = files.videos.pop();
    let audio = files.audio.pop();
    if video.is_none() && audio.is_none() {
        return Err("Nenhum vídeo ou áudio reconhecido nesta pasta.".into());
    }
    let (duration, embedded_audio, layout, credits) = if let Some(path) = &video {
        let (duration, embedded_audio, layout, credits): (_, _, ClipLayout, ClipCredits) =
            read_result(
                python_command(app)?
                    .args(["-B", "-m", "material_extraction.clips", "probe"])
                    .arg(path)
                    .arg(&root)
                    .output()
                    .map_err(|_| "Não foi possível iniciar Python.")?,
            )?;
        (duration, embedded_audio, Some(layout), Some(credits))
    } else {
        (0, false, None, None)
    };
    let raw: Vec<_> = files
        .tracks
        .iter()
        .filter(|p| !p.to_string_lossy().ends_with(".readable.vtt"))
        .cloned()
        .collect();
    files
        .tracks
        .retain(|p| !raw.iter().any(|r| r.with_extension("readable.vtt") == *p));
    files.tracks.sort_by_key(|p| {
        (
            !p.components().any(|c| c.as_os_str() == "automatic"),
            p.clone(),
        )
    });
    let streams = app.state::<MediaStreams>();
    let mut urls = vec![];
    let mut open = |path: &PathBuf| {
        let url = streams
            .open(path)
            .map_err(|e| format!("Falha ao abrir mídia: {e}"))?;
        urls.push(url.clone());
        Ok::<_, String>(url)
    };
    let video_url = video.as_ref().map(&mut open).transpose()?;
    let audio_url = match audio.as_ref().map(&mut open).transpose() {
        Ok(url) => url,
        Err(e) => {
            for url in urls {
                let _ = streams.close(&url);
            }
            return Err(e);
        }
    };
    let state = app.state::<Folders>();
    let id = state.next.fetch_add(1, Ordering::Relaxed);
    #[cfg(target_os = "android")]
    let selected_name = crate::android::label(app, &root)?;
    let material = Material {
        id,
        #[cfg(target_os = "android")]
        name: selected_name,
        #[cfg(not(target_os = "android"))]
        name: root
            .file_name()
            .unwrap_or_default()
            .to_string_lossy()
            .into(),
        tracks: files
            .tracks
            .iter()
            .map(|p| p.strip_prefix(&root).unwrap().to_string_lossy().into())
            .collect(),
        video: video_url,
        audio: audio_url,
        duration,
        embedded_audio,
        layout,
        credits,
    };
    state.open.lock().unwrap().insert(
        id,
        Arc::new(Folder {
            root,
            video,
            audio,
            tracks: files.tracks,
            urls,
            job: Mutex::default(),
        }),
    );
    Ok(material)
}

#[tauri::command]
pub async fn clip_open(
    app: tauri::AppHandle,
    #[allow(unused_variables)] events: Channel<serde_json::Value>,
) -> Result<Option<Material>, String> {
    #[cfg(target_os = "android")]
    return tauri::async_runtime::spawn_blocking(move || {
        let _job = crate::android::ActiveJob::start(&app)?;
        crate::android::pick_folder(&app, true, Some(events))?
            .map(|p| load(&app, p))
            .transpose()
    })
    .await
    .map_err(|_| "Falha ao abrir o material.")?;
    #[cfg(desktop)]
    tauri::async_runtime::spawn_blocking(move || {
        app.dialog()
            .file()
            .set_title("Abrir pasta do material")
            .blocking_pick_folder()
            .map(|p| load(&app, p.into_path().map_err(|_| "Escolha uma pasta local.")?))
            .transpose()
    })
    .await
    .map_err(|_| "Falha ao abrir o material.")?
}

#[tauri::command]
pub async fn clip_captions(
    app: tauri::AppHandle,
    id: u64,
    track: usize,
) -> Result<Vec<(u64, u64, String)>, String> {
    let folder = app.state::<Folders>().get(id)?;
    tauri::async_runtime::spawn_blocking(move || {
        let track = folder.tracks.get(track).ok_or("Legenda inválida.")?;
        read_result(
            python_command(&app)?
                .args(["-B", "-m", "material_extraction.clips", "captions"])
                .arg(track)
                .output()
                .map_err(|_| "Falha ao iniciar a leitura de legendas.")?,
        )
    })
    .await
    .map_err(|_| "Falha ao ler legenda.")?
}

#[tauri::command]
pub async fn clip_frame(app: tauri::AppHandle, id: u64, anchor: String) -> Result<String, String> {
    validate_anchor(&anchor)?;
    let folder = app.state::<Folders>().get(id)?;
    if folder.video.is_none() {
        return Err("O corte precisa de um vídeo.".into());
    }
    tauri::async_runtime::spawn_blocking(move || {
        read_result(
            python_command(&app)?
                .args(["-B", "-m", "material_extraction.clips", "frame"])
                .arg(&folder.root)
                .arg(anchor)
                .output()
                .map_err(|_| "Não foi possível preparar a prévia.")?,
        )
    })
    .await
    .map_err(|_| "Falha ao preparar a prévia.")?
}

#[derive(Deserialize, Serialize)]
pub struct ClipOutro {
    transition: String,
    phrase: u8,
    verse: u8,
}

impl ClipOutro {
    fn validate(&self) -> Result<(), String> {
        if !["dissolve", "slide", "wipe", "recede"].contains(&self.transition.as_str())
            || self.phrase > 2
            || self.verse > 0
        {
            return Err("Escolha um encerramento válido.".into());
        }
        Ok(())
    }
}

#[tauri::command]
pub async fn clip_outro(app: tauri::AppHandle, outro: ClipOutro) -> Result<String, String> {
    outro.validate()?;
    tauri::async_runtime::spawn_blocking(move || {
        read_result(
            python_command(&app)?
                .args(["-B", "-m", "material_extraction.clips", "outro"])
                .arg(serde_json::to_string(&outro).map_err(|_| "Encerramento inválido.")?)
                .output()
                .map_err(|_| "Falha ao preparar o encerramento.")?,
        )
    })
    .await
    .map_err(|_| "Falha ao preparar o encerramento.")?
}

fn validate_anchor(anchor: &str) -> Result<(), String> {
    if anchor.chars().count() > 160 {
        return Err("O texto âncora aceita até 160 caracteres.".into());
    }
    if anchor.contains('\0') {
        return Err("O texto âncora contém um caractere inválido.".into());
    }
    Ok(())
}

#[derive(Deserialize, Serialize)]
pub struct CaptionPosition {
    x: f64,
    y: f64,
}

#[derive(Deserialize)]
#[serde(rename_all = "camelCase")]
pub struct ClipRenderOptions {
    start: u64,
    end: u64,
    anchor: String,
    outro: ClipOutro,
    caption_position: CaptionPosition,
    #[serde(default = "default_caption_scale")]
    caption_scale: u16,
}

fn default_caption_scale() -> u16 {
    100
}

#[tauri::command]
pub async fn clip_render(
    app: tauri::AppHandle,
    id: u64,
    track: usize,
    options: ClipRenderOptions,
    events: Channel<ClipProgress>,
) -> Result<String, String> {
    let ClipRenderOptions {
        start,
        end,
        anchor,
        outro,
        caption_position,
        caption_scale,
    } = options;
    if !(50..=200).contains(&caption_scale) {
        return Err("O tamanho da legenda deve ficar entre 50% e 200%.".into());
    }
    if !caption_position.x.is_finite()
        || !caption_position.y.is_finite()
        || !(0.0..=100.0).contains(&caption_position.x)
        || !(0.0..=100.0).contains(&caption_position.y)
    {
        return Err("Posição da legenda inválida.".into());
    }
    validate_anchor(&anchor)?;
    outro.validate()?;
    tauri::async_runtime::spawn_blocking(move || {
        #[cfg(target_os = "android")]
        let _active = crate::android::ActiveJob::start(&app)?;
        let state = app.state::<Folders>();
        let folders = state.open.lock().unwrap();
        let folder = folders.get(&id).cloned().ok_or("Abra a pasta novamente.")?;
        let mut job = folder.job.lock().unwrap();
        if job.is_some() {
            return Err("Há uma exportação em andamento.".into());
        }
        #[cfg(target_os = "android")]
        crate::android::prepare_publish(&app, &folder.root)?;
        let mut child = python_command(&app)?
            .args(["-B", "-m", "material_extraction.clips", "render"])
            .arg(&folder.root)
            .arg(
                folder
                    .video
                    .as_ref()
                    .ok_or("O corte precisa de um vídeo.")?,
            )
            .arg(folder.audio.as_deref().unwrap_or(Path::new("")))
            .arg(folder.tracks.get(track).ok_or("Selecione a legenda.")?)
            .args([start.to_string(), end.to_string()])
            .arg(anchor)
            .arg(serde_json::to_string(&outro).map_err(|_| "Encerramento inválido.")?)
            .arg(serde_json::to_string(&caption_position).map_err(|_| "Posição inválida.")?)
            .arg(caption_scale.to_string())
            .stdin(Stdio::piped())
            .stdout(Stdio::piped())
            .stderr(Stdio::piped())
            .spawn()
            .map_err(|_| "Não foi possível iniciar a exportação.")?;
        *job = Some(RenderJob {
            input: child.stdin.take(),
        });
        drop(job);
        drop(folders);
        let stdout = child
            .stdout
            .take()
            .expect("stdout foi configurado como pipe");
        let result = std::thread::scope(|scope| {
            let reader = scope.spawn(|| {
                let mut path = None;
                for line in BufReader::new(stdout).lines() {
                    if let Ok(event) = serde_json::from_str::<RenderEvent>(&line?) {
                        match event {
                            RenderEvent::Progress(progress) => {
                                let _ = events.send(progress);
                            }
                            RenderEvent::Result { path: output } => path = Some(output),
                        }
                    }
                }
                Ok::<_, std::io::Error>(path)
            });
            let output = child
                .wait_with_output()
                .map_err(|_| "Falha ao acompanhar a exportação.")?;
            if !output.status.success() {
                return read_result(output);
            }
            reader
                .join()
                .ok()
                .and_then(Result::ok)
                .flatten()
                .ok_or_else(|| "O processador de mídia não retornou o caminho do corte.".into())
        });
        #[cfg(target_os = "android")]
        let result = result.and_then(|path: String| {
            let name = crate::android::publish_exports(&app, &folder.root)?;
            Ok({
                format!(
                    "{name}/Cortes/{}",
                    Path::new(&path)
                        .file_name()
                        .unwrap_or_default()
                        .to_string_lossy()
                )
            })
        });
        folder.job.lock().unwrap().take();
        result
    })
    .await
    .map_err(|_| "Falha na exportação.")?
}

#[tauri::command]
pub async fn clip_cancel(app: tauri::AppHandle, id: u64) -> Result<(), String> {
    tauri::async_runtime::spawn_blocking(move || {
        let folder = app.state::<Folders>().get(id)?;
        if let Some(job) = folder.job.lock().unwrap().as_mut() {
            job.input.take();
        }
        #[cfg(target_os = "android")]
        crate::android::cancel_publish(&app, &folder.root)?;
        Ok(())
    })
    .await
    .map_err(|_| "Não foi possível cancelar o corte.")?
}
#[tauri::command]
pub fn clip_close(app: tauri::AppHandle, id: u64) {
    if let Some(folder) = app.state::<Folders>().open.lock().unwrap().remove(&id) {
        folder.job.lock().unwrap().take();
        for url in &folder.urls {
            let _ = app.state::<MediaStreams>().close(url);
        }
    }
}

#[tauri::command]
pub async fn clip_show_exports(app: tauri::AppHandle, id: u64) -> Result<(), String> {
    tauri::async_runtime::spawn_blocking(move || {
        show_exports(app.clone(), app.state::<Folders>(), id)
    })
    .await
    .map_err(|_| "Não foi possível abrir os cortes.")?
}

fn show_exports(
    #[allow(unused_variables)] app: tauri::AppHandle,
    state: State<Folders>,
    id: u64,
) -> Result<(), String> {
    let folder = state.get(id)?;
    let path = folder.root.join("Cortes");
    if !path.is_dir() || path.is_symlink() {
        return Err("A pasta do corte já não está disponível.".into());
    }
    #[cfg(target_os = "android")]
    return crate::android::show_exports(&app, &folder.root);
    #[cfg(desktop)]
    {
        let opener = if cfg!(windows) {
            "explorer.exe"
        } else if cfg!(target_os = "macos") {
            "open"
        } else {
            "xdg-open"
        };
        let mut child = std::process::Command::new(opener)
            .arg(path)
            .spawn()
            .map_err(|_| "Não foi possível abrir o gerenciador de arquivos.")?;
        std::thread::spawn(move || {
            let _ = child.wait();
        });
        Ok(())
    }
}

#[tauri::command]
pub async fn clip_open_indexed_video(
    app: tauri::AppHandle,
    video_id: String,
) -> Result<Material, String> {
    tauri::async_runtime::spawn_blocking(move || {
        let data_dir = crate::sermon_rag::rag_data_dir(&app)?;
        let folder = crate::sermon_rag::resolve_authorized_video_folder(&data_dir, &video_id)?;
        load(&app, folder)
    })
    .await
    .map_err(|_| "Falha ao abrir a gravação citada.".to_owned())?
}

#[tauri::command]
pub async fn clip_cancel_open(app: tauri::AppHandle) -> Result<(), String> {
    #[cfg(target_os = "android")]
    return tauri::async_runtime::spawn_blocking(move || crate::android::cancel_import(&app))
        .await
        .map_err(|_| "Não foi possível cancelar a abertura.")?;
    #[cfg(not(target_os = "android"))]
    {
        let _ = app;
        Ok(())
    }
}
