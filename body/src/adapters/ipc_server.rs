use std::env;
use std::io;
use std::path::{Path, PathBuf};
use std::sync::Arc;

use crate::application::dispatcher::CommandDispatcher;
use crate::domain::ports::SystemExecutor;

#[cfg(unix)]
const MAX_LINE_BYTES: usize = 64 * 1024;
#[cfg(unix)]
const MAX_CONCURRENT_CONNS: usize = 16;

pub fn default_socket_path() -> PathBuf {
    match env::var_os("XDG_RUNTIME_DIR") {
        Some(dir) if !dir.is_empty() => PathBuf::from(dir).join("kaelix.sock"),
        _ => PathBuf::from("/tmp/kaelix.sock"),
    }
}

#[cfg(unix)]
struct ConnGuard(Arc<std::sync::atomic::AtomicUsize>);

#[cfg(unix)]
impl Drop for ConnGuard {
    fn drop(&mut self) {
        self.0.fetch_sub(1, std::sync::atomic::Ordering::AcqRel);
    }
}

#[cfg(unix)]
pub fn run_unix_server<E>(
    socket_path: &Path,
    dispatcher: Arc<CommandDispatcher<E>>,
) -> io::Result<()>
where
    E: SystemExecutor + 'static,
{
    use std::fs::{self, Permissions};
    use std::os::unix::fs::PermissionsExt;
    use std::os::unix::net::UnixListener;
    use std::sync::atomic::{AtomicUsize, Ordering};
    use std::thread;

    if let Some(parent) = socket_path.parent() {
        fs::create_dir_all(parent)?;
    }
    match fs::remove_file(socket_path) {
        Ok(()) => {}
        Err(err) if err.kind() == io::ErrorKind::NotFound => {}
        Err(err) => return Err(err),
    }

    let listener = UnixListener::bind(socket_path)?;
    fs::set_permissions(socket_path, Permissions::from_mode(0o600))?;

    let active_conns = Arc::new(AtomicUsize::new(0));

    for incoming in listener.incoming() {
        match incoming {
            Ok(stream) => {
                if active_conns.fetch_add(1, Ordering::AcqRel) >= MAX_CONCURRENT_CONNS {
                    active_conns.fetch_sub(1, Ordering::AcqRel);
                    eprintln!(
                        "[kaelix-body] límite de conexiones IPC alcanzado ({MAX_CONCURRENT_CONNS})"
                    );
                    continue;
                }
                let guard = ConnGuard(Arc::clone(&active_conns));
                let dispatcher = Arc::clone(&dispatcher);
                thread::spawn(move || {
                    let _guard = guard;
                    if let Err(err) = handle_connection(stream, &dispatcher) {
                        eprintln!("[kaelix-body] error de conexión IPC: {err}");
                    }
                });
            }
            Err(err) => {
                eprintln!("[kaelix-body] error aceptando conexión IPC: {err}");
            }
        }
    }

    Ok(())
}

#[cfg(unix)]
fn handle_connection<E: SystemExecutor>(
    stream: std::os::unix::net::UnixStream,
    dispatcher: &CommandDispatcher<E>,
) -> io::Result<()> {
    use std::io::{BufRead, BufReader, Read, Write};

    let mut writer = stream.try_clone()?;
    let mut reader = BufReader::new(stream);
    let mut line = String::new();

    loop {
        line.clear();
        let bytes_read = reader
            .by_ref()
            .take((MAX_LINE_BYTES + 1) as u64)
            .read_line(&mut line)?;
        if bytes_read == 0 {
            break;
        }
        if bytes_read > MAX_LINE_BYTES {
            let resp = crate::domain::protocol::CommandResponse::denied(
                "unknown",
                format!("Mensaje excede el límite máximo de {MAX_LINE_BYTES} bytes."),
                0.0,
            );
            let payload = resp
                .to_ndjson()
                .map_err(|err| io::Error::new(io::ErrorKind::InvalidData, err))?;
            writer.write_all(payload.as_bytes())?;
            writer.flush()?;
            break;
        }
        if line.trim().is_empty() {
            continue;
        }
        let response = dispatcher.handle_line(&line);
        let payload = response
            .to_ndjson()
            .map_err(|err| io::Error::new(io::ErrorKind::InvalidData, err))?;
        writer.write_all(payload.as_bytes())?;
        writer.flush()?;
    }

    Ok(())
}

#[cfg(not(unix))]
pub fn run_unix_server<E>(
    _socket_path: &Path,
    _dispatcher: Arc<CommandDispatcher<E>>,
) -> io::Result<()>
where
    E: SystemExecutor + 'static,
{
    Err(io::Error::new(
        io::ErrorKind::Unsupported,
        "Named Pipes para Windows se implementará en la siguiente iteración.",
    ))
}
