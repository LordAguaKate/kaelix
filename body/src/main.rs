use std::env;
use std::path::PathBuf;
use std::sync::Arc;

use kaelix_body::adapters::ipc_server::{default_socket_path, run_unix_server};
use kaelix_body::adapters::os_executor::OsSystemExecutor;
use kaelix_body::application::dispatcher::CommandDispatcher;

fn main() {
    let socket_path = env::var_os("KAELIX_IPC_SOCKET")
        .filter(|val| !val.is_empty())
        .map(PathBuf::from)
        .unwrap_or_else(default_socket_path);

    let dispatcher = Arc::new(CommandDispatcher::new(OsSystemExecutor));
    println!(
        "kaelix-body v{} escuchando en {}",
        env!("CARGO_PKG_VERSION"),
        socket_path.display()
    );

    if let Err(err) = run_unix_server(&socket_path, dispatcher) {
        eprintln!("[kaelix-body] error fatal en servidor IPC: {err}");
        std::process::exit(1);
    }
}
