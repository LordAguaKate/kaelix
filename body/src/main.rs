use std::sync::Arc;

use kaelix_body::adapters::ipc_server::{default_socket_path, run_unix_server};
use kaelix_body::adapters::os_executor::OsSystemExecutor;
use kaelix_body::application::dispatcher::CommandDispatcher;
use kaelix_body::config::load_config;

fn main() {
    let loaded = match load_config(None) {
        Ok(loaded) => loaded,
        Err(err) => {
            eprintln!("[kaelix-body] error de configuración: {err}");
            std::process::exit(1);
        }
    };

    if let Some(path) = &loaded.loaded_from {
        println!("[Config] Cargada desde {}", path.display());
    } else {
        println!("[Config] Usando valores por defecto (sin config.toml).");
    }

    let socket_path = loaded.config.resolve_socket_path(default_socket_path);
    let executor = OsSystemExecutor::new(loaded.config.body.apps);
    let dispatcher = Arc::new(CommandDispatcher::new(executor));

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
