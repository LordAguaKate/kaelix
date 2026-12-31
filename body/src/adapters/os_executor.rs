use std::fs;
use std::process::{Command, Stdio};
use std::thread;

use chrono::{Datelike, Local, Timelike, Weekday};
use serde_json::{Map, Value};

use crate::config::BodyAppsConfig;
use crate::domain::ports::{
    ActionOutput, AllowedApp, DatetimeField, MediaCommand, StatusMetric, SystemExecutor, WebTarget,
};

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

fn spanish_weekday(day: Weekday) -> &'static str {
    match day {
        Weekday::Mon => "lunes",
        Weekday::Tue => "martes",
        Weekday::Wed => "miércoles",
        Weekday::Thu => "jueves",
        Weekday::Fri => "viernes",
        Weekday::Sat => "sábado",
        Weekday::Sun => "domingo",
    }
}

fn spanish_month(month: u32) -> &'static str {
    match month {
        1 => "enero",
        2 => "febrero",
        3 => "marzo",
        4 => "abril",
        5 => "mayo",
        6 => "junio",
        7 => "julio",
        8 => "agosto",
        9 => "septiembre",
        10 => "octubre",
        11 => "noviembre",
        12 => "diciembre",
        _ => "",
    }
}

fn format_spanish_time(hour: u32, minute: u32) -> String {
    if hour == 1 {
        format!("Es la 1:{minute:02}.")
    } else {
        format!("Son las {hour}:{minute:02}.")
    }
}

fn parse_wpctl_volume(output: &str) -> Result<(u8, bool), String> {
    let muted = output.contains("[MUTED]");
    let mut parts = output.split_whitespace();
    if parts.next() != Some("Volume:") {
        return Err(format!("Salida inesperada de wpctl: '{}'", output.trim()));
    }
    let raw_num = parts
        .next()
        .ok_or_else(|| format!("Falta el valor de volumen en '{}'", output.trim()))?;
    let level: f32 = raw_num
        .parse()
        .map_err(|_| format!("No se pudo interpretar el volumen '{raw_num}'."))?;
    let pct = (level * 100.0).round().clamp(0.0, 150.0) as u8;
    Ok((pct, muted))
}

fn parse_meminfo(content: &str) -> Option<(f64, f64, u8)> {
    let mut total_kb: Option<u64> = None;
    let mut avail_kb: Option<u64> = None;

    for line in content.lines() {
        if let Some(rest) = line.strip_prefix("MemTotal:") {
            total_kb = rest.split_whitespace().next().and_then(|v| v.parse().ok());
        } else if let Some(rest) = line.strip_prefix("MemAvailable:") {
            avail_kb = rest.split_whitespace().next().and_then(|v| v.parse().ok());
        }
    }

    let total = total_kb?;
    let avail = avail_kb?;
    if total == 0 {
        return None;
    }

    let used = total.saturating_sub(avail);
    let used_gb = used as f64 / (1024.0 * 1024.0);
    let total_gb = total as f64 / (1024.0 * 1024.0);
    let pct = ((used as f64 / total as f64) * 100.0)
        .round()
        .clamp(0.0, 100.0) as u8;
    Some((used_gb, total_gb, pct))
}

fn parse_loadavg_1m(content: &str) -> Option<f64> {
    content.split_whitespace().next()?.parse().ok()
}

fn translate_battery_status(raw: &str) -> &'static str {
    match raw.trim() {
        "Charging" => "cargando",
        "Discharging" => "descargando",
        "Full" => "carga completa",
        "Not charging" => "conectada sin cargar",
        _ => "",
    }
}

#[cfg(target_os = "linux")]
fn read_battery_info() -> Option<(u8, String)> {
    let entries = fs::read_dir("/sys/class/power_supply").ok()?;
    for entry in entries.flatten() {
        let path = entry.path();
        let name = entry.file_name();
        let is_bat_name = name.to_string_lossy().starts_with("BAT");
        let is_bat_type = fs::read_to_string(path.join("type"))
            .map(|t| t.trim() == "Battery")
            .unwrap_or(false);

        if !is_bat_name && !is_bat_type {
            continue;
        }

        let capacity_raw = fs::read_to_string(path.join("capacity")).ok()?;
        let capacity: u8 = capacity_raw.trim().parse().ok()?;
        let status_raw = fs::read_to_string(path.join("status")).unwrap_or_default();
        return Some((capacity, translate_battery_status(&status_raw).to_string()));
    }
    None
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

    fn system_status(&self, metric: StatusMetric) -> Result<ActionOutput, String> {
        #[cfg(target_os = "linux")]
        {
            let mut parts: Vec<String> = Vec::new();
            let mut data = Map::new();

            if matches!(metric, StatusMetric::All | StatusMetric::Battery) {
                if let Some((pct, status)) = read_battery_info() {
                    data.insert("battery_percent".to_string(), Value::from(pct));
                    if !status.is_empty() {
                        data.insert("battery_status".to_string(), Value::String(status.clone()));
                        parts.push(format!("Batería al {pct} por ciento, {status}."));
                    } else {
                        parts.push(format!("Batería al {pct} por ciento."));
                    }
                } else if metric == StatusMetric::Battery {
                    parts.push("Este equipo no tiene batería detectada.".to_string());
                }
            }

            if matches!(metric, StatusMetric::All | StatusMetric::Memory) {
                let raw_mem = fs::read_to_string("/proc/meminfo")
                    .map_err(|err| format!("No se pudo leer /proc/meminfo: {err}"))?;
                let (used_gb, total_gb, pct) = parse_meminfo(&raw_mem)
                    .ok_or_else(|| "No se pudo interpretar el uso de memoria RAM.".to_string())?;
                data.insert("memory_used_gb".to_string(), Value::from(used_gb));
                data.insert("memory_total_gb".to_string(), Value::from(total_gb));
                data.insert("memory_percent".to_string(), Value::from(pct));
                parts.push(format!(
                    "Memoria RAM al {pct} por ciento, {used_gb:.1} de {total_gb:.1} gigas."
                ));
            }

            if matches!(metric, StatusMetric::All | StatusMetric::Cpu) {
                let threads = thread::available_parallelism()
                    .map(usize::from)
                    .unwrap_or(1);
                let raw_load = fs::read_to_string("/proc/loadavg")
                    .map_err(|err| format!("No se pudo leer /proc/loadavg: {err}"))?;
                let load_1m = parse_loadavg_1m(&raw_load)
                    .ok_or_else(|| "No se pudo interpretar la carga de CPU.".to_string())?;
                let pct = ((load_1m / threads as f64) * 100.0)
                    .round()
                    .clamp(0.0, 100.0) as u8;
                data.insert("cpu_load_1m".to_string(), Value::from(load_1m));
                data.insert("cpu_threads".to_string(), Value::from(threads));
                data.insert("cpu_percent".to_string(), Value::from(pct));
                parts.push(format!("Carga de CPU alrededor del {pct} por ciento."));
            }

            Ok(ActionOutput {
                message: parts.join(" "),
                data: Some(data),
            })
        }

        #[cfg(not(target_os = "linux"))]
        {
            let _ = metric;
            Err(
                "Estado del sistema pendiente de implementar en este sistema operativo."
                    .to_string(),
            )
        }
    }

    fn get_datetime(&self, field: DatetimeField) -> Result<ActionOutput, String> {
        let now = Local::now();
        let time_text = format_spanish_time(now.hour(), now.minute());
        let date_text = format!(
            "Hoy es {} {} de {} de {}.",
            spanish_weekday(now.weekday()),
            now.day(),
            spanish_month(now.month()),
            now.year()
        );

        let message = match field {
            DatetimeField::Time => time_text,
            DatetimeField::Date => date_text,
            DatetimeField::All => format!("{date_text} {time_text}"),
        };

        let mut data = Map::new();
        data.insert("iso".to_string(), Value::String(now.to_rfc3339()));
        data.insert(
            "time".to_string(),
            Value::String(format!("{:02}:{:02}", now.hour(), now.minute())),
        );
        data.insert(
            "date".to_string(),
            Value::String(format!(
                "{:04}-{:02}-{:02}",
                now.year(),
                now.month(),
                now.day()
            )),
        );

        Ok(ActionOutput {
            message,
            data: Some(data),
        })
    }

    fn media_control(&self, command: MediaCommand) -> Result<ActionOutput, String> {
        #[cfg(target_os = "linux")]
        {
            if command == MediaCommand::GetVolume {
                let output = Command::new("wpctl")
                    .args(["get-volume", "@DEFAULT_AUDIO_SINK@"])
                    .stdin(Stdio::null())
                    .output()
                    .map_err(|err| format!("No se pudo ejecutar 'wpctl': {err}"))?;

                if !output.status.success() {
                    return Err(format!(
                        "'wpctl' terminó con código {:?}",
                        output.status.code()
                    ));
                }

                let stdout = String::from_utf8_lossy(&output.stdout);
                let (pct, muted) = parse_wpctl_volume(&stdout)?;
                let mut data = Map::new();
                data.insert("level".to_string(), Value::from(pct));
                data.insert("muted".to_string(), Value::from(muted));

                let message = if muted {
                    format!("El volumen está al {pct} por ciento, en silencio.")
                } else {
                    format!("El volumen está al {pct} por ciento.")
                };

                return Ok(ActionOutput {
                    message,
                    data: Some(data),
                });
            }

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
                MediaCommand::GetVolume => unreachable!(),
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

    fn open_url(&self, target: WebTarget) -> Result<ActionOutput, String> {
        #[cfg(target_os = "linux")]
        {
            let final_url = target.to_url();
            let mut child = Command::new("xdg-open")
                .arg(&final_url)
                .stdin(Stdio::null())
                .stdout(Stdio::null())
                .stderr(Stdio::null())
                .spawn()
                .map_err(|err| format!("No se pudo abrir el enlace con 'xdg-open': {err}"))?;

            let pid = child.id();
            thread::spawn(move || {
                let _ = child.wait();
            });

            let mut data = Map::new();
            data.insert("url".to_string(), Value::String(final_url));
            data.insert("pid".to_string(), Value::from(pid));

            Ok(ActionOutput {
                message: target.spoken_label(),
                data: Some(data),
            })
        }

        #[cfg(not(target_os = "linux"))]
        {
            let _ = target;
            Err("Apertura de enlaces pendiente en este sistema operativo.".to_string())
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

    #[test]
    fn parses_wpctl_volume_active_and_muted() {
        assert_eq!(parse_wpctl_volume("Volume: 0.65\n"), Ok((65, false)));
        assert_eq!(parse_wpctl_volume("Volume: 0.40 [MUTED]\n"), Ok((40, true)));
        assert!(parse_wpctl_volume("Unexpected output").is_err());
    }

    #[test]
    fn parses_proc_meminfo_and_loadavg() {
        let sample = "MemTotal:       16777216 kB\nMemFree:         2097152 kB\nMemAvailable:    8388608 kB\n";
        let (used_gb, total_gb, pct) = parse_meminfo(sample).expect("meminfo válido");
        assert!((used_gb - 8.0).abs() < 0.01);
        assert!((total_gb - 16.0).abs() < 0.01);
        assert_eq!(pct, 50);

        assert_eq!(parse_loadavg_1m("1.25 0.90 0.70 2/412 9876\n"), Some(1.25));
    }

    #[test]
    fn formats_spanish_time_singular_and_plural() {
        assert_eq!(format_spanish_time(1, 5), "Es la 1:05.");
        assert_eq!(format_spanish_time(14, 30), "Son las 14:30.");
    }
}
