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
use tauri_plugin_dialog::DialogExt;

#[derive(Default)]
pub struct Sessions {
    next: AtomicU64,
    inputs: Mutex<HashMap<u64, ChildStdin>>,
}

fn send(input: &mut ChildStdin, request: &Value) -> Result<(), String> {
    serde_json::to_writer(&mut *input, request)
        .and_then(|_| input.write_all(b"\n").map_err(serde_json::Error::io))
        .and_then(|_| input.flush().map_err(serde_json::Error::io))
        .map_err(|_| "A sessão de extração foi encerrada. Feche e reabra a aba.".to_owned())
}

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
pub fn extraction_open(
    app: tauri::AppHandle,
    state: State<'_, Sessions>,
    events: Channel<Value>,
) -> Result<u64, String> {
    if cfg!(target_os = "android") || cfg!(target_os = "ios") {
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
pub fn extraction_request(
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
