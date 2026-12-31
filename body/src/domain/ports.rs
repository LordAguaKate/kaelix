use std::fmt::Write;

use serde_json::{Map, Value};

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum MediaCommand {
    PlayPause,
    Next,
    Previous,
    VolumeUp(u8),
    VolumeDown(u8),
    SetVolume(u8),
    GetVolume,
    Mute,
}

impl MediaCommand {
    pub fn from_params(params: &Map<String, Value>) -> Result<Self, String> {
        let raw = params
            .get("command")
            .and_then(Value::as_str)
            .ok_or_else(|| "Falta el parámetro 'command'.".to_string())?;

        match raw.trim().to_ascii_lowercase().as_str() {
            "play_pause" => Ok(Self::PlayPause),
            "next" => Ok(Self::Next),
            "previous" => Ok(Self::Previous),
            "mute" => Ok(Self::Mute),
            "get_volume" => Ok(Self::GetVolume),
            "volume_up" => Ok(Self::VolumeUp(parse_step(params)?)),
            "volume_down" => Ok(Self::VolumeDown(parse_step(params)?)),
            "set_volume" => Ok(Self::SetVolume(parse_level(params)?)),
            _ => Err("Parámetro 'command' inválido o fuera de la lista blanca.".to_string()),
        }
    }
}

fn parse_step(params: &Map<String, Value>) -> Result<u8, String> {
    match params.get("step") {
        None | Some(Value::Null) => Ok(5),
        Some(val) => match val.as_u64() {
            Some(n) if (1..=50).contains(&n) => Ok(n as u8),
            _ => Err("El parámetro 'step' debe ser un entero entre 1 y 50.".to_string()),
        },
    }
}

fn parse_level(params: &Map<String, Value>) -> Result<u8, String> {
    match params.get("level").and_then(Value::as_u64) {
        Some(n) if n <= 100 => Ok(n as u8),
        _ => Err("El parámetro 'level' debe ser un entero entre 0 y 100.".to_string()),
    }
}

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum DatetimeField {
    All,
    Time,
    Date,
}

impl DatetimeField {
    pub fn from_params(params: &Map<String, Value>) -> Result<Self, String> {
        match params.get("field") {
            None | Some(Value::Null) => Ok(Self::All),
            Some(val) => match val
                .as_str()
                .map(|s| s.trim().to_ascii_lowercase())
                .as_deref()
            {
                Some("all") => Ok(Self::All),
                Some("time") => Ok(Self::Time),
                Some("date") => Ok(Self::Date),
                _ => Err("El parámetro 'field' debe ser 'time', 'date' o 'all'.".to_string()),
            },
        }
    }
}

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum StatusMetric {
    All,
    Battery,
    Memory,
    Cpu,
}

impl StatusMetric {
    pub fn from_params(params: &Map<String, Value>) -> Result<Self, String> {
        match params.get("metric") {
            None | Some(Value::Null) => Ok(Self::All),
            Some(val) => match val
                .as_str()
                .map(|s| s.trim().to_ascii_lowercase())
                .as_deref()
            {
                Some("all") => Ok(Self::All),
                Some("battery") => Ok(Self::Battery),
                Some("memory") => Ok(Self::Memory),
                Some("cpu") => Ok(Self::Cpu),
                _ => Err(
                    "El parámetro 'metric' debe ser 'battery', 'memory', 'cpu' o 'all'."
                        .to_string(),
                ),
            },
        }
    }
}

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum AllowedApp {
    Terminal,
    Browser,
    Files,
    Editor,
}

impl AllowedApp {
    pub fn parse(raw: &str) -> Option<Self> {
        match raw.trim().to_ascii_lowercase().as_str() {
            "terminal" => Some(Self::Terminal),
            "browser" => Some(Self::Browser),
            "files" => Some(Self::Files),
            "editor" => Some(Self::Editor),
            _ => None,
        }
    }
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub enum WebTarget {
    Url(String),
    Search(String),
}

impl WebTarget {
    pub fn from_params(params: &Map<String, Value>) -> Result<Self, String> {
        if let Some(raw_url) = params.get("url").and_then(Value::as_str) {
            let trimmed = raw_url.trim();
            if !trimmed.is_empty() {
                validate_https_url(trimmed)?;
                return Ok(Self::Url(trimmed.to_string()));
            }
        }

        if let Some(raw_query) = params.get("query").and_then(Value::as_str) {
            let trimmed = raw_query.trim();
            if trimmed.is_empty() {
                return Err("El parámetro 'query' no puede estar vacío.".to_string());
            }
            if trimmed.len() > 200 || trimmed.chars().any(char::is_control) {
                return Err("El parámetro 'query' es inválido o demasiado largo.".to_string());
            }
            return Ok(Self::Search(trimmed.to_string()));
        }

        Err("Se requiere 'url' (https://...) o 'query' para abrir en el navegador.".to_string())
    }

    pub fn to_url(&self) -> String {
        match self {
            Self::Url(url) => url.clone(),
            Self::Search(query) => {
                format!("https://www.google.com/search?q={}", percent_encode(query))
            }
        }
    }

    pub fn spoken_label(&self) -> String {
        match self {
            Self::Url(url) => {
                let host = extract_host(url).unwrap_or("el sitio web");
                let clean_host = host.strip_prefix("www.").unwrap_or(host);
                format!("Abriendo {clean_host} en el navegador.")
            }
            Self::Search(query) => format!("Buscando {query} en el navegador."),
        }
    }
}

fn validate_https_url(url: &str) -> Result<(), String> {
    if url.len() > 512 {
        return Err("La URL supera el límite permitido de 512 caracteres.".to_string());
    }
    if url
        .chars()
        .any(|c| c.is_whitespace() || c.is_control() || matches!(c, '<' | '>' | '"' | '\'' | '\\'))
    {
        return Err("La URL contiene caracteres no permitidos.".to_string());
    }
    let rest = url
        .strip_prefix("https://")
        .ok_or_else(|| "Solo se permiten enlaces seguros que inicien con https://.".to_string())?;
    let authority = rest.split(['/', '?', '#']).next().unwrap_or("");
    if authority.is_empty() || authority.contains('@') {
        return Err("La URL no contiene un dominio válido.".to_string());
    }
    let host = authority.split(':').next().unwrap_or("");
    if host.is_empty() || !host.contains('.') || host.starts_with('.') || host.ends_with('.') {
        return Err("La URL debe apuntar a un dominio válido.".to_string());
    }
    Ok(())
}

fn extract_host(url: &str) -> Option<&str> {
    let rest = url.strip_prefix("https://")?;
    let authority = rest.split(['/', '?', '#']).next()?;
    let host = authority.split(':').next()?;
    (!host.is_empty()).then_some(host)
}

fn percent_encode(input: &str) -> String {
    let mut out = String::with_capacity(input.len());
    for byte in input.bytes() {
        match byte {
            b'A'..=b'Z' | b'a'..=b'z' | b'0'..=b'9' | b'-' | b'_' | b'.' | b'~' => {
                out.push(byte as char);
            }
            b' ' => out.push('+'),
            other => {
                let _ = write!(out, "%{other:02X}");
            }
        }
    }
    out
}

pub type JsonMap = Map<String, Value>;
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct ActionOutput {
    pub message: String,
    pub data: Option<JsonMap>,
}

pub trait SystemExecutor: Send + Sync {
    fn system_info(&self) -> Result<ActionOutput, String>;
    fn system_status(&self, metric: StatusMetric) -> Result<ActionOutput, String>;
    fn get_datetime(&self, field: DatetimeField) -> Result<ActionOutput, String>;
    fn media_control(&self, command: MediaCommand) -> Result<ActionOutput, String>;
    fn open_app(&self, app: AllowedApp) -> Result<ActionOutput, String>;
    fn open_url(&self, target: WebTarget) -> Result<ActionOutput, String>;
}
