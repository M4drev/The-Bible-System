//! Ponte nativa isolada para o worker `sermon-rag` (indexação e busca local em pregações).
use serde_json::{json, Value};
use std::{
    collections::HashMap,
    fs,
    io::{BufRead, BufReader, Write},
    path::{Path, PathBuf},
    process::{ChildStdin, Command, Stdio},
    sync::{
        atomic::{AtomicU64, Ordering},
        Mutex,
    },
};
use tauri::{ipc::Channel, Manager, State};
#[cfg(desktop)]
use tauri_plugin_dialog::DialogExt;

const SOURCES_REGISTRY_FILE: &str = "sources.json";
const MAX_RAG_REQUEST_BYTES: usize = 50_000;

#[derive(Default)]
pub struct Sessions {
    next: AtomicU64,
    inputs: Mutex<HashMap<u64, ChildStdin>>,
}

pub fn rag_data_dir(app: &tauri::AppHandle) -> Result<PathBuf, String> {
    Ok(app
        .path()
        .app_local_data_dir()
        .map_err(|_| "Não foi possível localizar o diretório de dados locais.".to_owned())?
        .join("sermon-rag"))
}

pub fn is_safe_video_id(value: &str) -> bool {
    let len = value.len();
    if !(1..=128).contains(&len) {
        return false;
    }
    let mut chars = value.chars();
    let Some(first) = chars.next() else {
        return false;
    };
    if !first.is_ascii_alphanumeric() {
        return false;
    }
    chars.all(|ch| ch.is_ascii_alphanumeric() || matches!(ch, '.' | '_' | ':' | '-'))
}

fn ensure_no_symlink_ancestors(path: &Path) -> Result<(), String> {
    let mut current = Some(path);
    while let Some(candidate) = current {
        if let Ok(meta) = fs::symlink_metadata(candidate) {
            if meta.file_type().is_symlink() {
                return Err("Links simbólicos não são permitidos nos caminhos de acervo.".into());
            }
        }
        current = candidate.parent();
    }
    Ok(())
}

/// Resolve a pasta canônica de uma gravação previamente indexada a partir de `sources.json`.
pub fn resolve_authorized_video_folder(data_dir: &Path, video_id: &str) -> Result<PathBuf, String> {
    if !is_safe_video_id(video_id) {
        return Err("Identificador de gravação inválido.".into());
    }
    ensure_no_symlink_ancestors(data_dir)?;
    let registry_path = data_dir.join(SOURCES_REGISTRY_FILE);
    ensure_no_symlink_ancestors(&registry_path)?;
    if !registry_path.is_file() {
        return Err(
            "Registro de gravações indexadas não encontrado. Indexe a pasta da pregação primeiro."
                .into(),
        );
    }
    let raw = fs::read_to_string(&registry_path)
        .map_err(|_| "Não foi possível ler o registro local de gravações indexadas.".to_owned())?;
    let parsed: Value = serde_json::from_str(&raw)
        .map_err(|_| "O registro local de gravações indexadas está inválido.".to_owned())?;
    if parsed.get("schema_version").and_then(Value::as_u64) != Some(1) {
        return Err("Versão incompatível do registro de gravações indexadas.".into());
    }

    let active_version = parsed
        .get("active_index_version")
        .and_then(Value::as_str)
        .unwrap_or("v1");
    let indexes = parsed
        .get("indexes")
        .and_then(Value::as_object)
        .ok_or("Registro de índices ausente.")?;

    let entry = indexes
        .get(active_version)
        .and_then(Value::as_object)
        .and_then(|ver_map| ver_map.get(video_id))
        .or_else(|| {
            indexes
                .values()
                .filter_map(Value::as_object)
                .find_map(|ver_map| ver_map.get(video_id))
        })
        .ok_or_else(|| {
            "Esta gravação não consta no registro local de fontes indexadas.".to_owned()
        })?;

    let raw_folder = entry
        .get("folder_path")
        .and_then(Value::as_str)
        .map(str::trim)
        .filter(|s| !s.is_empty())
        .ok_or("O endereço local desta gravação não está registrado.")?;

    let folder_path = PathBuf::from(raw_folder);
    ensure_no_symlink_ancestors(&folder_path)?;
    if !folder_path.is_dir() {
        return Err(
            "A pasta local desta gravação não está mais disponível no endereço indexado. Reindexe a nova localização ou abra a pasta manualmente em Materiais."
                .into(),
        );
    }

    let manifest_path = folder_path.join("manifest.json");
    ensure_no_symlink_ancestors(&manifest_path)?;
    if !manifest_path.is_file() {
        return Err(
            "O manifest.json da gravação não foi encontrado na pasta indexada. Reindexe a gravação."
                .into(),
        );
    }
    let manifest_raw = fs::read_to_string(&manifest_path)
        .map_err(|_| "Não foi possível ler o manifest.json da gravação citada.".to_owned())?;
    let manifest_json: Value = serde_json::from_str(&manifest_raw)
        .map_err(|_| "O manifest.json da gravação citada está inválido.".to_owned())?;
    let manifest_video_id = manifest_json
        .get("source")
        .and_then(|src| src.get("id"))
        .and_then(Value::as_str)
        .unwrap_or("");
    if manifest_video_id != video_id {
        return Err(
            "O manifest.json da pasta não corresponde ao identificador da gravação citada.".into(),
        );
    }

    folder_path
        .canonicalize()
        .map_err(|_| "Não foi possível acessar a pasta canônica da gravação.".to_owned())
}

fn resolve_rag_root(app: &tauri::AppHandle) -> Result<PathBuf, String> {
    if let Ok(resource_root) = app
        .path()
        .resolve("sermon-rag", tauri::path::BaseDirectory::Resource)
    {
        if resource_root.join("sermon_rag/bridge.py").is_file() {
            return Ok(resource_root);
        }
    }
    let dev_root = Path::new(env!("CARGO_MANIFEST_DIR")).join("../tools/sermon-rag");
    if dev_root.join("sermon_rag/bridge.py").is_file() {
        return dev_root
            .canonicalize()
            .map_err(|_| "Não foi possível resolver o diretório do worker sermon-rag.".to_owned());
    }
    Err("O núcleo sermon-rag está ausente dos recursos do aplicativo. Recompile o Tauri.".into())
}

fn resolve_rag_python_executable(rag_root: &Path) -> std::ffi::OsString {
    if let Some(explicit) = std::env::var_os("TBS_RAG_PYTHON").filter(|v| !v.is_empty()) {
        return explicit;
    }
    let venv_rel = if cfg!(windows) {
        ".venv/Scripts/python.exe"
    } else {
        ".venv/bin/python"
    };
    let local_venv = rag_root.join(venv_rel);
    if local_venv.is_file() {
        return local_venv.into_os_string();
    }
    let repo_venv = Path::new(env!("CARGO_MANIFEST_DIR"))
        .join("../tools/sermon-rag")
        .join(venv_rel);
    if repo_venv.is_file() {
        return repo_venv.into_os_string();
    }
    if cfg!(windows) {
        "python".into()
    } else {
        "python3".into()
    }
}

fn rag_python_command(app: &tauri::AppHandle) -> Result<Command, String> {
    #[cfg(not(desktop))]
    {
        let _ = app;
        return Err("A busca local em pregações está disponível no computador.".into());
    }
    #[cfg(desktop)]
    {
        let root = resolve_rag_root(app)?;
        let python = resolve_rag_python_executable(&root);
        let mut command = Command::new(python);
        command.current_dir(root);
        Ok(command)
    }
}

fn send(input: &mut ChildStdin, request: &Value) -> Result<(), String> {
    serde_json::to_writer(&mut *input, request)
        .and_then(|_| input.write_all(b"\n").map_err(serde_json::Error::io))
        .and_then(|_| input.flush().map_err(serde_json::Error::io))
        .map_err(|_| "A sessão de busca foi encerrada. Feche e reabra a aba.".to_owned())
}

#[tauri::command]
pub async fn rag_open(app: tauri::AppHandle, events: Channel<Value>) -> Result<u64, String> {
    tauri::async_runtime::spawn_blocking(move || {
        open_session(app.clone(), app.state::<Sessions>(), events)
    })
    .await
    .map_err(|_| "Não foi possível iniciar o serviço de busca em pregações.".to_owned())?
}

fn open_session(
    app: tauri::AppHandle,
    state: State<'_, Sessions>,
    events: Channel<Value>,
) -> Result<u64, String> {
    let data_dir = rag_data_dir(&app)?;
    let mut child = rag_python_command(&app)?
        .args(["-B", "-u", "-m", "sermon_rag.bridge"])
        .env("TBS_RAG_DATA_DIR", data_dir)
        .stdin(Stdio::piped())
        .stdout(Stdio::piped())
        .stderr(Stdio::inherit())
        .spawn()
        .map_err(|_| {
            "Ambiente Python do RAG não encontrado. Prepare tools/sermon-rag/.venv ou configure TBS_RAG_PYTHON."
                .to_owned()
        })?;

    let input = child
        .stdin
        .take()
        .ok_or("Não foi possível comunicar com o serviço de busca.")?;
    let output = child
        .stdout
        .take()
        .ok_or("Não foi possível ler o serviço de busca.")?;

    let id = state.next.fetch_add(1, Ordering::Relaxed);
    state
        .inputs
        .lock()
        .map_err(|_| "Falha no controle da sessão de busca.")?
        .insert(id, input);

    std::thread::spawn(move || {
        for line in BufReader::new(output).lines() {
            let Ok(line) = line else { break };
            if let Ok(value) = serde_json::from_str::<Value>(&line) {
                if events.send(value).is_err() {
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
        let _ = events.send(json!({
            "event": "closed",
            "value": match status {
                Ok(status) if status.success() => "Sessão de busca encerrada.",
                _ => "O serviço de busca foi encerrado inesperadamente. Confira tools/sermon-rag/.venv e reabra a aba.",
            }
        }));
    });
    Ok(id)
}

fn validate_rag_request(request: &Value) -> Result<(), String> {
    let serialized = request.to_string();
    if serialized.len() > MAX_RAG_REQUEST_BYTES || serialized.contains('\0') {
        return Err("Solicitação de busca inválida ou extensa demais.".into());
    }
    let action = request
        .get("action")
        .and_then(Value::as_str)
        .unwrap_or_default();
    match action {
        "status" | "cancel" => Ok(()),
        "index" => {
            let folder = request
                .get("folder")
                .and_then(Value::as_str)
                .map(str::trim)
                .unwrap_or("");
            if folder.is_empty() {
                return Err("Escolha a pasta da gravação ou de downloads para indexar.".into());
            }
            Ok(())
        }
        "remove_video" => {
            let vid = request
                .get("video_id")
                .and_then(Value::as_str)
                .map(str::trim)
                .unwrap_or("");
            if !is_safe_video_id(vid) {
                return Err("Identificador de gravação inválido.".into());
            }
            Ok(())
        }
        "search" => {
            let q = request
                .get("query")
                .and_then(Value::as_str)
                .map(str::trim)
                .unwrap_or("");
            if q.is_empty() {
                return Err("Digite uma consulta para buscar.".into());
            }
            Ok(())
        }
        "ask" => {
            let q = request
                .get("question")
                .and_then(Value::as_str)
                .map(str::trim)
                .unwrap_or("");
            if q.is_empty() {
                return Err("Digite uma pergunta para consultar o acervo.".into());
            }
            Ok(())
        }
        _ => Err("Operação de busca desconhecida.".into()),
    }
}

#[tauri::command]
pub async fn rag_request(app: tauri::AppHandle, id: u64, request: Value) -> Result<(), String> {
    validate_rag_request(&request)?;
    tauri::async_runtime::spawn_blocking(move || {
        let state = app.state::<Sessions>();
        let mut inputs = state
            .inputs
            .lock()
            .map_err(|_| "Falha no controle da sessão de busca.".to_owned())?;
        send(
            inputs
                .get_mut(&id)
                .ok_or_else(|| "Sessão de busca encerrada. Reabra a aba.".to_owned())?,
            &request,
        )
    })
    .await
    .map_err(|_| "Não foi possível comunicar com o serviço de busca.".to_owned())?
}

#[tauri::command]
pub fn rag_close(state: State<'_, Sessions>, id: u64) -> Result<(), String> {
    state
        .inputs
        .lock()
        .map_err(|_| "Falha no controle da sessão de busca.".to_owned())?
        .remove(&id);
    Ok(())
}

pub fn close_all(app: &tauri::AppHandle) {
    if let Ok(mut inputs) = app.state::<Sessions>().inputs.lock() {
        inputs.clear();
    }
}

#[tauri::command]
pub async fn rag_pick_folder(app: tauri::AppHandle) -> Result<Option<String>, String> {
    #[cfg(not(desktop))]
    {
        let _ = app;
        Err("A seleção de pasta para indexação está disponível no computador.".into())
    }
    #[cfg(desktop)]
    {
        tauri::async_runtime::spawn_blocking(move || {
            app.dialog()
                .file()
                .set_title("Selecionar pasta de gravações para indexar")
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
}

#[cfg(test)]
mod tests {
    use super::*;
    use tempfile::TempDir;

    fn write_registry(data_dir: &Path, video_id: &str, folder_path: &Path) {
        let payload = json!({
            "schema_version": 1,
            "active_index_version": "v1",
            "last_folder": folder_path,
            "indexes": {
                "v1": {
                    video_id: {
                        "video_id": video_id,
                        "video_title": "O Filho Pródigo",
                        "preacher_name": "Canal Teste",
                        "folder_path": folder_path,
                        "language": "pt-BR",
                        "source_hash": "a".repeat(64),
                        "chunk_count": 2,
                        "indexed_at": "2026-12-29T20:00:00Z"
                    }
                }
            }
        });
        fs::write(
            data_dir.join(SOURCES_REGISTRY_FILE),
            serde_json::to_string_pretty(&payload).unwrap(),
        )
        .unwrap();
    }

    #[test]
    fn resolves_valid_indexed_folder_and_verifies_manifest_video_id() {
        let temp = TempDir::new().unwrap();
        let data_dir = temp.path().join("rag");
        let rev_dir = temp.path().join("youtube-PrdG01Lc15X");
        fs::create_dir_all(&data_dir).unwrap();
        fs::create_dir_all(&rev_dir).unwrap();
        fs::write(
            rev_dir.join("manifest.json"),
            r#"{"schema_version":1,"source":{"id":"PrdG01Lc15X","title":"Teste"}}"#,
        )
        .unwrap();
        write_registry(&data_dir, "PrdG01Lc15X", &rev_dir);

        let resolved = resolve_authorized_video_folder(&data_dir, "PrdG01Lc15X").unwrap();
        assert_eq!(resolved, rev_dir.canonicalize().unwrap());

        // Se o manifest.json pertencer a outro video_id, bloqueia.
        fs::write(
            rev_dir.join("manifest.json"),
            r#"{"schema_version":1,"source":{"id":"OutroVideo9","title":"Teste"}}"#,
        )
        .unwrap();
        let err = resolve_authorized_video_folder(&data_dir, "PrdG01Lc15X").unwrap_err();
        assert!(err.contains("não corresponde"));
    }

    #[test]
    fn rejects_unsafe_ids_missing_folders_and_symlinks() {
        let temp = TempDir::new().unwrap();
        let data_dir = temp.path().join("rag");
        fs::create_dir_all(&data_dir).unwrap();

        assert!(resolve_authorized_video_folder(&data_dir, "../escape").is_err());
        assert!(resolve_authorized_video_folder(&data_dir, "bad/id").is_err());

        let missing_dir = temp.path().join("removed-folder");
        write_registry(&data_dir, "GoneVid0001", &missing_dir);
        let missing_err = resolve_authorized_video_folder(&data_dir, "GoneVid0001").unwrap_err();
        assert!(missing_err.contains("não está mais disponível"));

        #[cfg(unix)]
        {
            let real_dir = temp.path().join("real-rev");
            fs::create_dir_all(&real_dir).unwrap();
            fs::write(
                real_dir.join("manifest.json"),
                r#"{"schema_version":1,"source":{"id":"SymVid00001","title":"Teste"}}"#,
            )
            .unwrap();
            let link_dir = temp.path().join("link-rev");
            std::os::unix::fs::symlink(&real_dir, &link_dir).unwrap();
            write_registry(&data_dir, "SymVid00001", &link_dir);
            let sym_err = resolve_authorized_video_folder(&data_dir, "SymVid00001").unwrap_err();
            assert!(sym_err.contains("simbólicos"));
        }
    }

    #[test]
    fn validates_rag_ipc_requests() {
        assert!(validate_rag_request(&json!({"action": "status"})).is_ok());
        assert!(validate_rag_request(&json!({"action": "cancel"})).is_ok());
        assert!(validate_rag_request(&json!({"action": "index", "folder": "/tmp/x"})).is_ok());
        assert!(validate_rag_request(&json!({"action": "index", "folder": "   "})).is_err());
        assert!(
            validate_rag_request(&json!({"action": "remove_video", "video_id": "../x"})).is_err()
        );
        assert!(validate_rag_request(&json!({"action": "ask", "question": "Quem falou?"})).is_ok());
        assert!(validate_rag_request(&json!({"action": "unknown"})).is_err());
    }
}
