use serde_json::{Map, Value};

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum MediaCommand {
    PlayPause,
    Next,
    Previous,
    VolumeUp(u8),
    VolumeDown(u8),
    SetVolume(u8),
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
pub struct ActionOutput {
    pub message: String,
    pub data: Option<Map<String, Value>>,
}

pub trait SystemExecutor: Send + Sync {
    fn system_info(&self) -> Result<ActionOutput, String>;
    fn media_control(&self, command: MediaCommand) -> Result<ActionOutput, String>;
    fn open_app(&self, app: AllowedApp) -> Result<ActionOutput, String>;
}
