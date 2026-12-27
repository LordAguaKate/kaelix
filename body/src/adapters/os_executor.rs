use std::process::{Command, Stdio};
use std::thread;

use serde_json::{Map, Value};

use crate::domain::ports::{ActionOutput, AllowedApp, MediaCommand, SystemExecutor};

pub struct OsSystemExecutor;

impl SystemExecutor for OsSystemExecutor {
    fn system_info(&self) -> Result<ActionOutput, String> {
        let threads = thread::available_parallelism()
            .map(usize::from)
            .unwrap_or(1);

        let mut data = Map::new();
        data.insert(
            "os".to_string(),
            Value::String(std::env::consts::OS.to_string()),
        );
        data.insert(
            "arch".to_string(),
            Value::String(std::env::consts::ARCH.to_string()),
        );
        data.insert("cpu_threads".to_string(), Value::from(threads));

        Ok(ActionOutput {
            message: format!(
                "Sistema {} ({}) con {} hilos lógicos.",
                std::env::consts::OS,
                std::env::consts::ARCH,
                threads
            ),
            data: Some(data),
        })
    }

    fn media_control(&self, command: MediaCommand) -> Result<ActionOutput, String> {
        #[cfg(target_os = "linux")]
        {
            let (program, args, label): (&str, &[&str], &str) = match command {
                MediaCommand::PlayPause => {
                    ("playerctl", &["play-pause"], "Reproducción alternada.")
                }
                MediaCommand::Next => ("playerctl", &["next"], "Siguiente pista."),
                MediaCommand::Previous => ("playerctl", &["previous"], "Pista anterior."),
                MediaCommand::VolumeUp => (
                    "wpctl",
                    &["set-volume", "@DEFAULT_AUDIO_SINK@", "5%+"],
                    "Volumen subido un 5%.",
                ),
                MediaCommand::VolumeDown => (
                    "wpctl",
                    &["set-volume", "@DEFAULT_AUDIO_SINK@", "5%-"],
                    "Volumen bajado un 5%.",
                ),
                MediaCommand::Mute => (
                    "wpctl",
                    &["set-mute", "@DEFAULT_AUDIO_SINK@", "toggle"],
                    "Silencio alternado.",
                ),
            };

            let status = Command::new(program)
                .args(args)
                .stdin(Stdio::null())
                .stdout(Stdio::null())
                .stderr(Stdio::null())
                .status()
                .map_err(|err| format!("No se pudo ejecutar '{program}': {err}"))?;

            if !status.success() {
                return Err(format!(
                    "'{program}' terminó con código {:?}",
                    status.code()
                ));
            }

            Ok(ActionOutput {
                message: label.to_string(),
                data: None,
            })
        }

        #[cfg(not(target_os = "linux"))]
        {
            let _ = command;
            Err(
                "Control multimedia pendiente de implementar en este sistema operativo."
                    .to_string(),
            )
        }
    }

    fn open_app(&self, app: AllowedApp) -> Result<ActionOutput, String> {
        #[cfg(target_os = "linux")]
        {
            let candidates: &[&str] = match app {
                AllowedApp::Terminal => &["kitty", "alacritty", "foot", "wezterm", "konsole"],
                AllowedApp::Browser => &["zen-browser", "firefox", "chromium", "google-chrome"],
                AllowedApp::Files => &["dolphin", "thunar", "nautilus"],
                AllowedApp::Editor => &["antigravity", "code", "zed"],
            };

            for bin in candidates {
                if let Ok(mut child) = Command::new(bin)
                    .stdin(Stdio::null())
                    .stdout(Stdio::null())
                    .stderr(Stdio::null())
                    .spawn()
                {
                    let pid = child.id();
                    thread::spawn(move || {
                        let _ = child.wait();
                    });
                    let mut data = Map::new();
                    data.insert("binary".to_string(), Value::String((*bin).to_string()));
                    data.insert("pid".to_string(), Value::from(pid));
                    return Ok(ActionOutput {
                        message: format!("Aplicación '{bin}' iniciada."),
                        data: Some(data),
                    });
                }
            }

            Err(format!(
                "No se encontró ninguna aplicación instalada para {app:?}."
            ))
        }

        #[cfg(not(target_os = "linux"))]
        {
            let _ = app;
            Err("Lanzador de aplicaciones pendiente en este sistema operativo.".to_string())
        }
    }
}
