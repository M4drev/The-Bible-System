//! Transporte local de um arquivo já validado, sem acesso a diretórios pela URL.
use crate::package::PackageResult;
use std::{
    collections::HashMap,
    fs::File,
    io::{Read, Seek, SeekFrom},
    path::{Path, PathBuf},
    sync::{
        atomic::{AtomicBool, AtomicUsize, Ordering},
        Arc, Mutex,
    },
};
use tiny_http::{Header, Method, Request, Response, Server, StatusCode};

#[derive(Default)]
pub struct MediaStreams(Mutex<HashMap<String, Session>>);
struct Session {
    server: Arc<Server>,
    alive: Arc<AtomicBool>,
}
impl Drop for Session {
    fn drop(&mut self) {
        self.alive.store(false, Ordering::Release);
        self.server.unblock();
    }
}
struct StreamReader {
    file: std::io::Take<File>,
    alive: Arc<AtomicBool>,
}
impl Read for StreamReader {
    fn read(&mut self, bytes: &mut [u8]) -> std::io::Result<usize> {
        if !self.alive.load(Ordering::Acquire) {
            return Ok(0);
        }
        self.file.read(bytes)
    }
}
fn header(name: &str, value: &str) -> PackageResult<Header> {
    Header::from_bytes(name, value).map_err(|_| "Cabeçalho de mídia inválido".into())
}

impl MediaStreams {
    pub fn open(&self, path: &Path) -> PackageResult<String> {
        let mime = match path
            .extension()
            .and_then(|s| s.to_str())
            .unwrap_or("")
            .to_ascii_lowercase()
            .as_str()
        {
            "mp3" => "audio/mpeg",
            "mkv" => "video/x-matroska",
            "mp4" | "m4v" => "video/mp4",
            "mov" => "video/quicktime",
            "webm" => "video/webm",
            "m4a" => "audio/mp4",
            "wav" => "audio/wav",
            "opus" | "ogg" => "audio/ogg",
            "flac" => "audio/flac",
            _ => return Err("Formato de mídia não reconhecido".into()),
        };
        let mut sessions = self.0.lock().map_err(|_| "Player local indisponível")?;
        if sessions.len() >= 8 {
            return Err("Feche um dos players antes de abrir outra mídia".into());
        }
        let server = Arc::new(Server::http((std::net::Ipv4Addr::LOCALHOST, 0))?);
        let port = server
            .server_addr()
            .to_ip()
            .ok_or("Endereço local indisponível")?
            .port();
        let mut random = [0u8; 32];
        getrandom::fill(&mut random)?;
        let token = random
            .iter()
            .map(|b| format!("{b:02x}"))
            .collect::<String>();
        let route = format!("/{token}");
        let host = format!("127.0.0.1:{port}");
        let url = format!("http://{host}{route}");
        let alive = Arc::new(AtomicBool::new(true));
        let active = Arc::new(AtomicUsize::new(0));
        let serving = server.clone();
        let running = alive.clone();
        let file = path.to_path_buf();
        std::thread::spawn(move || {
            while running.load(Ordering::Acquire) {
                let request = match serving.recv() {
                    Ok(r) => r,
                    Err(_) => break,
                };
                if !running.load(Ordering::Acquire) {
                    break;
                }
                if active.fetch_add(1, Ordering::AcqRel) >= 4 {
                    active.fetch_sub(1, Ordering::Release);
                    let _ = request.respond(Response::empty(429));
                    continue;
                }
                let (path, route, host, alive, active) = (
                    file.clone(),
                    route.clone(),
                    host.clone(),
                    running.clone(),
                    active.clone(),
                );
                std::thread::spawn(move || {
                    if let Err(error) = serve(request, path, &route, &host, mime, alive) {
                        eprintln!("Falha no transporte local de mídia: {error}");
                    }
                    active.fetch_sub(1, Ordering::Release);
                });
            }
        });
        sessions.insert(url.clone(), Session { server, alive });
        Ok(url)
    }
    pub fn close(&self, url: &str) -> PackageResult<()> {
        self.0
            .lock()
            .map_err(|_| "Player local indisponível")?
            .remove(url);
        Ok(())
    }
}

fn serve(
    request: Request,
    path: PathBuf,
    route: &str,
    host: &str,
    mime: &str,
    alive: Arc<AtomicBool>,
) -> PackageResult<()> {
    let host_matches = request
        .headers()
        .iter()
        .any(|h| h.field.equiv("Host") && h.value.as_str() == host);
    let origin_allowed = request
        .headers()
        .iter()
        .filter(|h| h.field.equiv("Origin"))
        .all(|h| {
            [
                "tauri://localhost",
                "http://tauri.localhost",
                "https://tauri.localhost",
                "http://localhost:1420",
            ]
            .contains(&h.value.as_str())
        });
    if request.url() != route || !host_matches || !origin_allowed {
        request.respond(Response::empty(404))?;
        return Ok(());
    }
    if request.method() != &Method::Get && request.method() != &Method::Head {
        request.respond(Response::empty(405))?;
        return Ok(());
    }
    let mut file = File::open(path)?;
    let size = file.metadata()?.len();
    let range = request
        .headers()
        .iter()
        .find(|h| h.field.equiv("Range"))
        .map(|h| h.value.as_str());
    let (start, length, status) = if let Some(range) = range {
        match http_range::HttpRange::parse(range, size) {
            Ok(ranges) if ranges.len() == 1 => {
                let r = &ranges[0];
                (r.start, r.length, 206)
            }
            _ => {
                request.respond(
                    Response::empty(416)
                        .with_header(header("Content-Range", &format!("bytes */{size}"))?),
                )?;
                return Ok(());
            }
        }
    } else {
        (0, size, 200)
    };
    file.seek(SeekFrom::Start(start))?;
    let mut headers = vec![
        header("Content-Type", mime)?,
        header("Accept-Ranges", "bytes")?,
        header("Cache-Control", "no-store")?,
        header("X-Content-Type-Options", "nosniff")?,
    ];
    if status == 206 {
        headers.push(header(
            "Content-Range",
            &format!("bytes {start}-{}/{size}", start + length - 1),
        )?);
    }
    request.respond(
        Response::new(
            StatusCode(status),
            headers,
            StreamReader {
                file: file.take(length),
                alive,
            },
            Some(usize::try_from(length)?),
            None,
        )
        .with_chunked_threshold(usize::MAX),
    )?;
    Ok(())
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn only_serves_selected_file_supports_ranges_and_revokes_url() {
        let root = tempfile::tempdir().unwrap();
        let file = root.path().join("test.mp3");
        std::fs::write(&file, b"0123456789").unwrap();
        let streams = MediaStreams::default();
        let url = streams.open(&file).unwrap();
        let (host, route) = url
            .strip_prefix("http://")
            .unwrap()
            .split_once('/')
            .unwrap();
        fn get(host: &str, route: &str, range: &str) -> String {
            use std::io::Write;
            let mut socket = std::net::TcpStream::connect(host).unwrap();
            socket
                .set_read_timeout(Some(std::time::Duration::from_secs(2)))
                .unwrap();
            write!(
                socket,
                "GET /{route} HTTP/1.1\r\nHost: {host}\r\nConnection: close\r\n{range}\r\n"
            )
            .unwrap();
            let mut response = String::new();
            socket.read_to_string(&mut response).unwrap();
            response
        }
        let response = get(host, route, "Range: bytes=2-5\r\n");
        assert!(response.starts_with("HTTP/1.1 206"));
        assert!(response.ends_with("2345"));
        // Acima do limiar padrão do HTTP: continua finito e pesquisável por tempo.
        std::fs::write(&file, vec![b'x'; 40_000]).unwrap();
        let full = get(host, route, "");
        assert!(full
            .to_ascii_lowercase()
            .contains("content-length: 40000\r\n"));
        assert!(!full
            .to_ascii_lowercase()
            .contains("transfer-encoding: chunked"));
        assert!(get(host, "arbitrary/path", "").starts_with("HTTP/1.1 404"));
        assert!(get(host, route, "Range: bytes=999999-\r\n").starts_with("HTTP/1.1 416"));
        streams.close(&url).unwrap();
    }
}
