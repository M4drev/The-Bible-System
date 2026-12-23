//! Ponte restrita ao núcleo de extração incluído nos recursos do aplicativo.
use serde_json::{json, Value};
use std::{
    collections::HashMap,
    io::{BufRead, BufReader, Write},
    process::{ChildStdin, Command, Stdio},
    sync::{
        atomic::{AtomicU64, Ordering},
        Mutex,
    },
};
use tauri::{ipc::Channel, Manager, State};
#[cfg(desktop)]
use tauri_plugin_dialog::DialogExt;

#[derive(Default)]
pub struct Sessions {
    next: AtomicU64,
    inputs: Mutex<HashMap<u64, ChildStdin>>,
    #[cfg(target_os = "android")]
    destinations: Mutex<HashMap<u64, std::path::PathBuf>>,
    #[cfg(target_os = "android")]
    jobs: Mutex<HashMap<u64, crate::android::ActiveJob>>,
}

fn send(input: &mut ChildStdin, request: &Value) -> Result<(), String> {
    serde_json::to_writer(&mut *input, request)
        .and_then(|_| input.write_all(b"\n").map_err(serde_json::Error::io))
        .and_then(|_| input.flush().map_err(serde_json::Error::io))
        .map_err(|_| "A sessão de extração foi encerrada. Feche e reabra a aba.".to_owned())
}

#[cfg(target_os = "android")]
pub fn python_command(app: &tauri::AppHandle) -> Result<Command, String> {
    crate::android::python_command(app)
}

#[cfg(not(target_os = "android"))]
pub fn python_command(app: &tauri::AppHandle) -> Result<Command, String> {
    let root = app
        .path()
        .resolve("material-extraction", tauri::path::BaseDirectory::Resource)
        .map_err(|_| "Não foi possível localizar o extrator do aplicativo.".to_owned())?;
    if !root.join("material_extraction/bridge.py").is_file() {
        return Err(
            "O núcleo de extração está ausente dos recursos do aplicativo. Recompile o Tauri."
                .into(),
        );
    }
    let python = std::env::var_os("TBS_EXTRACTION_PYTHON").unwrap_or_else(|| {
        if cfg!(windows) {
            "python".into()
        } else {
            "python3".into()
        }
    });
    let mut command = Command::new(python);
    command.current_dir(root);
    Ok(command)
}

#[tauri::command]
pub async fn extraction_open(app: tauri::AppHandle, events: Channel<Value>) -> Result<u64, String> {
    tauri::async_runtime::spawn_blocking(move || {
        open_session(app.clone(), app.state::<Sessions>(), events)
    })
    .await
    .map_err(|_| "Não foi possível iniciar o extrator.")?
}

fn open_session(
    app: tauri::AppHandle,
    state: State<'_, Sessions>,
    events: Channel<Value>,
) -> Result<u64, String> {
    if cfg!(target_os = "ios") {
        return Err("A extração está disponível no aplicativo de computador.".into());
    }
    let mut child = python_command(&app)?
        .args(["-B", "-u", "-m", "material_extraction.bridge"])
        .env("TBS_EXTRACTION_SETTINGS", app.path().app_local_data_dir()
            .map_err(|_| "Não foi possível localizar as preferências de extração.".to_owned())?.join("extraction-settings.json"))
        .stdin(Stdio::piped()).stdout(Stdio::piped()).stderr(Stdio::inherit())
        .spawn().map_err(|_| "Python 3.11 ou posterior não encontrado. Instale o ambiente de extração ou configure TBS_EXTRACTION_PYTHON.".to_owned())?;
    let input = child
        .stdin
        .take()
        .ok_or("Não foi possível comunicar com o extrator.")?;
    let output = child
        .stdout
        .take()
        .ok_or("Não foi possível ler o extrator.")?;
    let id = state.next.fetch_add(1, Ordering::Relaxed);
    state
        .inputs
        .lock()
        .map_err(|_| "Falha no controle da extração.")?
        .insert(id, input);
    std::thread::spawn(move || {
        for line in BufReader::new(output).lines() {
            let Ok(line) = line else { break };
            if let Ok(value) = serde_json::from_str::<Value>(&line) {
                #[cfg(target_os = "android")]
                let value = {
                    let event = value.get("event").and_then(Value::as_str).unwrap_or("");
                    if ["complete", "cancelled", "error", "prepared"].contains(&event) {
                        let state = app.state::<Sessions>();
                        let destination = state
                            .destinations
                            .lock()
                            .ok()
                            .and_then(|d| d.get(&id).cloned());
                        if let Some(path) = destination.filter(|_| event != "prepared") {
                            let _ = events.send(json!({"event": "status", "value": "Salvando os arquivos na pasta selecionada…"}));
                            if let Err(error) = crate::android::publish(&app, &path) {
                                let _ = events.send(json!({"event": "error", "value": format!("Os arquivos ficaram salvos no aplicativo, mas a cópia para a pasta escolhida falhou: {error}. Renove o acesso à pasta e tente novamente.")}));
                                state.jobs.lock().ok().map(|mut j| j.remove(&id));
                                continue;
                            }
                        }
                        state.jobs.lock().ok().map(|mut j| j.remove(&id));
                    }
                    value
                };
                if events.send(value).is_err() {
                    // EOF no canal de entrada solicita cancelamento e encerra FFmpeg.
                    if let Ok(mut inputs) = app.state::<Sessions>().inputs.lock() {
                        inputs.remove(&id);
                    }
                    break;
                }
            }
        }
        let status = child.wait();
        #[cfg(target_os = "android")]
        {
            let state = app.state::<Sessions>();
            if let Ok(mut jobs) = state.jobs.lock() {
                jobs.remove(&id);
            }
            if let Ok(mut destinations) = state.destinations.lock() {
                destinations.remove(&id);
            };
        }
        if let Ok(mut inputs) = app.state::<Sessions>().inputs.lock() {
            inputs.remove(&id);
        }
        let _ = events.send(json!({"event": "closed", "value": match status {
            Ok(status) if status.success() => "Sessão de extração encerrada.",
            _ => "O extrator foi encerrado inesperadamente. Confira Python e as dependências e reabra a aba.",
        }}));
    });
    Ok(id)
}

#[tauri::command]
pub async fn extraction_request(
    app: tauri::AppHandle,
    id: u64,
    request: Value,
) -> Result<(), String> {
    tauri::async_runtime::spawn_blocking(move || {
        request_session(app.clone(), app.state::<Sessions>(), id, request)
    })
    .await
    .map_err(|_| "Não foi possível comunicar com o extrator.")?
}

fn request_session(
    #[allow(unused_variables)] app: tauri::AppHandle,
    state: State<'_, Sessions>,
    id: u64,
    request: Value,
) -> Result<(), String> {
    let action = request
        .get("action")
        .and_then(Value::as_str)
        .unwrap_or_default();
    if !["prepare", "select", "download", "cancel"].contains(&action)
        || request.to_string().len() > 200_000
    {
        return Err("Solicitação de extração inválida.".into());
    }
    #[cfg(target_os = "android")]
    if action == "prepare" {
        let destination = request
            .get("destination")
            .and_then(Value::as_str)
            .ok_or("Escolha o destino.")?;
        crate::android::label(&app, std::path::Path::new(destination))?;
        state
            .destinations
            .lock()
            .map_err(|_| "Controle de pastas indisponível.")?
            .insert(id, destination.into());
    }
    #[cfg(target_os = "android")]
    if ["prepare", "download"].contains(&action) {
        let mut jobs = state
            .jobs
            .lock()
            .map_err(|_| "Controle de operações indisponível.")?;
        if !jobs.contains_key(&id) {
            jobs.insert(id, crate::android::ActiveJob::start(&app)?);
        }
    }
    #[cfg(target_os = "android")]
    if ["download", "cancel"].contains(&action) {
        let destination = state
            .destinations
            .lock()
            .map_err(|_| "Controle de pastas indisponível.")?
            .get(&id)
            .cloned();
        if let Some(path) = destination {
            if action == "download" {
                crate::android::prepare_publish(&app, &path)?;
            } else {
                crate::android::cancel_publish(&app, &path)?;
            }
        }
    }
    let mut inputs = state
        .inputs
        .lock()
        .map_err(|_| "Falha no controle da extração.")?;
    send(
        inputs
            .get_mut(&id)
            .ok_or("Sessão de extração encerrada. Reabra a aba.")?,
        &request,
    )
}

#[tauri::command]
pub fn extraction_close(state: State<'_, Sessions>, id: u64) -> Result<(), String> {
    // Fechar stdin permite ao Python cancelar, salvar a revisão parcial e colher seus filhos.
    state
        .inputs
        .lock()
        .map_err(|_| "Falha no controle da extração.")?
        .remove(&id);
    Ok(())
}

pub fn close_all(app: &tauri::AppHandle) {
    if let Ok(mut inputs) = app.state::<Sessions>().inputs.lock() {
        inputs.clear();
    }
}

#[tauri::command]
pub async fn extraction_pick_folder(app: tauri::AppHandle) -> Result<Option<String>, String> {
    #[cfg(target_os = "android")]
    return tauri::async_runtime::spawn_blocking(move || {
        crate::android::pick_folder(&app, false, None)
            .map(|p| p.map(|p| p.to_string_lossy().into_owned()))
    })
    .await
    .map_err(|_| "Não foi possível escolher o destino.")?;
    #[cfg(desktop)]
    tauri::async_runtime::spawn_blocking(move || {
        app.dialog()
            .file()
            .set_title("Destino dos materiais")
            .blocking_pick_folder()
            .map(|p| {
                p.into_path()
                    .map(|p| p.to_string_lossy().into_owned())
                    .map_err(|_| "Escolha uma pasta local.".to_owned())
            })
            .transpose()
    })
    .await
    .map_err(|_| "Não foi possível abrir a seleção de pasta.".to_owned())?
}

#[tauri::command]
pub async fn extraction_folder_label(
    app: tauri::AppHandle,
    path: String,
) -> Result<String, String> {
    #[cfg(target_os = "android")]
    return tauri::async_runtime::spawn_blocking(move || {
        crate::android::label(&app, std::path::Path::new(&path))
    })
    .await
    .map_err(|_| "Não foi possível consultar a pasta.")?;
    #[cfg(not(target_os = "android"))]
    {
        let _ = app;
        Ok(path)
    }
}
