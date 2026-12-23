//! Adaptador Android: concessões SAF e ferramentas locais empacotadas.
use serde::Deserialize;
use serde_json::{json, Value};
use std::{path::PathBuf, sync::Mutex};
use tauri::{plugin::PluginHandle, Manager};

pub struct NativeAccess(pub PluginHandle<tauri::Wry>);
#[derive(Clone, Deserialize)]
struct Environment {
    runtime: PathBuf,
    native: PathBuf,
}
#[derive(Default)]
pub struct RuntimeEnvironment(Mutex<Option<Environment>>);

fn request(app: &tauri::AppHandle, method: &str, value: Value) -> Result<Value, String> {
    app.state::<NativeAccess>()
        .0
        .run_mobile_plugin(method, value)
        .map_err(|error| format!("Não foi possível concluir a operação no Android: {error}"))
}

pub fn python_command(app: &tauri::AppHandle) -> Result<std::process::Command, String> {
    let state = app.state::<RuntimeEnvironment>();
    let mut cached = state
        .0
        .lock()
        .map_err(|_| "Ferramentas Android indisponíveis.")?;
    if cached.is_none() {
        *cached = Some(
            serde_json::from_value(request(app, "environment", json!({}))?)
                .map_err(|_| "Pacote de ferramentas Android inválido.")?,
        );
    }
    let environment = cached.as_ref().expect("ambiente preparado");
    let root = &environment.runtime;
    let mut command = std::process::Command::new(environment.native.join("libpython.so"));
    command
        .current_dir(root.join("material-extraction"))
        .env("PYTHONHOME", root.join("usr"))
        .env("PYTHONNOUSERSITE", "1")
        .env("PYTHONUNBUFFERED", "1")
        .env("LD_LIBRARY_PATH", root.join("usr/lib"))
        .env(
            "PATH",
            format!("{}:/system/bin", root.join("bin").display()),
        )
        .env(
            "SSL_CERT_FILE",
            root.join("usr/lib/python3.12/site-packages/certifi/cacert.pem"),
        )
        .env("FONTCONFIG_FILE", root.join("fonts.conf"))
        .env("FONTCONFIG_PATH", root)
        .env("TBS_ANDROID_RUNTIME", root)
        .env(
            "TMPDIR",
            app.path()
                .app_cache_dir()
                .map_err(|_| "Cache indisponível.")?,
        );
    Ok(command)
}

pub fn pick_folder(
    app: &tauri::AppHandle,
    import_existing: bool,
    events: Option<tauri::ipc::Channel<Value>>,
) -> Result<Option<PathBuf>, String> {
    let value = request(
        app,
        "pickFolder",
        json!({"importExisting": import_existing, "events": events}),
    )?;
    match value.get("path") {
        Some(Value::String(path)) => Ok(Some(PathBuf::from(path))),
        Some(Value::Null) => Ok(None),
        _ => Err("O seletor não retornou uma pasta válida.".into()),
    }
}

pub fn publish(app: &tauri::AppHandle, path: &std::path::Path) -> Result<String, String> {
    let value = request(app, "publish", json!({"path": path}))?;
    Ok(value
        .get("name")
        .and_then(Value::as_str)
        .unwrap_or("pasta selecionada")
        .into())
}

pub fn publish_exports(app: &tauri::AppHandle, path: &std::path::Path) -> Result<String, String> {
    let value = request(app, "publish", json!({"path": path, "exportsOnly": true}))?;
    Ok(value
        .get("name")
        .and_then(Value::as_str)
        .unwrap_or("pasta selecionada")
        .into())
}

pub fn label(app: &tauri::AppHandle, path: &std::path::Path) -> Result<String, String> {
    let value = request(app, "label", json!({"path": path}))?;
    Ok(value
        .get("name")
        .and_then(Value::as_str)
        .unwrap_or("pasta selecionada")
        .into())
}

pub fn show_exports(app: &tauri::AppHandle, path: &std::path::Path) -> Result<(), String> {
    request(app, "showExports", json!({"path": path})).map(|_| ())
}

pub struct ActiveJob(tauri::AppHandle);
impl ActiveJob {
    pub fn start(app: &tauri::AppHandle) -> Result<Self, String> {
        request(app, "job", json!({"active": true}))?;
        Ok(Self(app.clone()))
    }
}
impl Drop for ActiveJob {
    fn drop(&mut self) {
        let _ = request(&self.0, "job", json!({"active": false}));
    }
}

pub fn cancel_import(app: &tauri::AppHandle) -> Result<(), String> {
    request(app, "cancelImport", json!({})).map(|_| ())
}

pub fn prepare_publish(app: &tauri::AppHandle, path: &std::path::Path) -> Result<(), String> {
    request(app, "preparePublish", json!({"path": path})).map(|_| ())
}
pub fn cancel_publish(app: &tauri::AppHandle, path: &std::path::Path) -> Result<(), String> {
    request(app, "cancelPublish", json!({"path": path})).map(|_| ())
}
