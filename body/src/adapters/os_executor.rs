use std::process::{Command, Stdio};
use std::thread;

use serde_json::{Map, Value};

use crate::config::BodyAppsConfig;
use crate::domain::ports::{ActionOutput, AllowedApp, MediaCommand, SystemExecutor};

#[derive(Debug, Clone, Default)]
pub struct OsSystemExecutor {
    apps: BodyAppsConfig,
}

impl OsSystemExecutor {
    pub fn new(apps: BodyAppsConfig) -> Self {
        Self { apps }
    }

    pub fn configured_binary(&self, app: AllowedApp) -> Option<&str> {
        match app {
            AllowedApp::Terminal => self.apps.terminal.as_deref(),
            AllowedApp::Browser => self.apps.browser.as_deref(),
            AllowedApp::Files => self.apps.files.as_deref(),
            AllowedApp::Editor => self.apps.editor.as_deref(),
        }
    }

    pub fn candidates_for(&self, app: AllowedApp) -> Vec<&str> {
        if let Some(configured) = self.configured_binary(app) {
            return vec![configured];
        }
        default_candidates(app).to_vec()
    }
}

fn default_candidates(app: AllowedApp) -> &'static [&'static str] {
    match app {
        AllowedApp::Terminal => &["kitty", "alacritty", "foot", "wezterm", "konsole"],
        AllowedApp::Browser => &["zen-browser", "firefox", "chromium", "google-chrome"],
        AllowedApp::Files => &["dolphin", "thunar", "nautilus"],
        AllowedApp::Editor => &["antigravity", "code", "zed"],
    }
}

#[cfg(target_os = "linux")]
fn spawn_app(bin: &str) -> Result<ActionOutput, std::io::Error> {
    let mut child = Command::new(bin)
        .stdin(Stdio::null())
        .stdout(Stdio::null())
        .stderr(Stdio::null())
        .spawn()?;

    let pid = child.id();
    thread::spawn(move || {
        let _ = child.wait();
    });

    let mut data = Map::new();
    data.insert("binary".to_string(), Value::String(bin.to_string()));
    data.insert("pid".to_string(), Value::from(pid));

    Ok(ActionOutput {
        message: format!("Aplicación '{bin}' iniciada."),
        data: Some(data),
    })
}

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
            let (program, args, label): (&str, Vec<String>, String) = match command {
                MediaCommand::PlayPause => (
                    "playerctl",
                    vec!["play-pause".to_string()],
                    "Reproducción alternada.".to_string(),
                ),
                MediaCommand::Next => (
                    "playerctl",
                    vec!["next".to_string()],
                    "Siguiente pista.".to_string(),
                ),
                MediaCommand::Previous => (
                    "playerctl",
                    vec!["previous".to_string()],
                    "Pista anterior.".to_string(),
                ),
                MediaCommand::VolumeUp(step) => (
                    "wpctl",
                    vec![
                        "set-volume".to_string(),
                        "-l".to_string(),
                        "1.0".to_string(),
                        "@DEFAULT_AUDIO_SINK@".to_string(),
                        format!("{step}%+"),
                    ],
                    format!("Volumen subido un {step} por ciento."),
                ),
                MediaCommand::VolumeDown(step) => (
                    "wpctl",
                    vec![
                        "set-volume".to_string(),
                        "@DEFAULT_AUDIO_SINK@".to_string(),
                        format!("{step}%-"),
                    ],
                    format!("Volumen bajado un {step} por ciento."),
                ),
                MediaCommand::SetVolume(level) => (
                    "wpctl",
                    vec![
                        "set-volume".to_string(),
                        "@DEFAULT_AUDIO_SINK@".to_string(),
                        format!("{level}%"),
                    ],
                    format!("Volumen ajustado al {level} por ciento."),
                ),
                MediaCommand::Mute => (
                    "wpctl",
                    vec![
                        "set-mute".to_string(),
                        "@DEFAULT_AUDIO_SINK@".to_string(),
                        "toggle".to_string(),
                    ],
                    "Silencio alternado.".to_string(),
                ),
            };

            let status = Command::new(program)
                .args(&args)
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
                message: label,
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
            if let Some(configured) = self.configured_binary(app) {
                return spawn_app(configured).map_err(|err| {
                    format!(
                        "No se pudo iniciar la aplicación configurada '{configured}' para {app:?}: {err}"
                    )
                });
            }

            for bin in default_candidates(app) {
                if let Ok(output) = spawn_app(bin) {
                    return Ok(output);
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

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn uses_default_candidates_when_app_not_configured() {
        let executor = OsSystemExecutor::default();
        assert_eq!(executor.candidates_for(AllowedApp::Terminal)[0], "kitty");
        assert_eq!(
            executor.candidates_for(AllowedApp::Editor)[0],
            "antigravity"
        );
    }

    #[test]
    fn prefers_configured_binary_override_over_defaults() {
        let executor = OsSystemExecutor::new(BodyAppsConfig {
            terminal: Some("alacritty".to_string()),
            editor: Some("nvim".to_string()),
            ..Default::default()
        });

        assert_eq!(executor.candidates_for(AllowedApp::Terminal), ["alacritty"]);
        assert_eq!(executor.candidates_for(AllowedApp::Editor), ["nvim"]);
        assert_eq!(
            executor.candidates_for(AllowedApp::Browser)[0],
            "zen-browser"
        );
    }

    #[cfg(target_os = "linux")]
    #[test]
    fn open_app_reports_error_for_missing_configured_binary() {
        let executor = OsSystemExecutor::new(BodyAppsConfig {
            terminal: Some("kaelix-nonexistent-binary-xyz".to_string()),
            ..Default::default()
        });

        let err = executor
            .open_app(AllowedApp::Terminal)
            .expect_err("debe fallar si el binario configurado no existe");
        assert!(err.contains("kaelix-nonexistent-binary-xyz"));
    }
}
