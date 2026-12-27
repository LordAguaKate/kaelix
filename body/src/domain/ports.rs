use serde_json::{Map, Value};

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum MediaCommand {
    PlayPause,
    Next,
    Previous,
    VolumeUp,
    VolumeDown,
    Mute,
}

impl MediaCommand {
    pub fn parse(raw: &str) -> Option<Self> {
        match raw.trim().to_ascii_lowercase().as_str() {
            "play_pause" => Some(Self::PlayPause),
            "next" => Some(Self::Next),
            "previous" => Some(Self::Previous),
            "volume_up" => Some(Self::VolumeUp),
            "volume_down" => Some(Self::VolumeDown),
            "mute" => Some(Self::Mute),
            _ => None,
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
pub struct ActionOutput {
    pub message: String,
    pub data: Option<Map<String, Value>>,
}

pub trait SystemExecutor: Send + Sync {
    fn system_info(&self) -> Result<ActionOutput, String>;
    fn media_control(&self, command: MediaCommand) -> Result<ActionOutput, String>;
    fn open_app(&self, app: AllowedApp) -> Result<ActionOutput, String>;
}
