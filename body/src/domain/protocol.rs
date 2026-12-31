use serde::{Deserialize, Serialize};
use serde_json::{Map, Value};

pub const PROTOCOL_VERSION: &str = "1.0";

#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum ActionName {
    Ping,
    SystemInfo,
    SystemStatus,
    GetDatetime,
    MediaControl,
    OpenApp,
    OpenUrl,
}

#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum CommandStatus {
    Ok,
    Error,
    Denied,
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct CommandRequest {
    pub protocol_version: String,
    pub request_id: String,
    pub action: ActionName,
    pub params: Map<String, Value>,
}

impl CommandRequest {
    pub fn from_ndjson(raw: &str) -> Result<Self, String> {
        let req: Self = serde_json::from_str(raw.trim()).map_err(|err| err.to_string())?;
        if req.protocol_version != PROTOCOL_VERSION {
            return Err(format!(
                "versión de protocolo no soportada: {}",
                req.protocol_version
            ));
        }
        if req.request_id.trim().is_empty() {
            return Err("request_id no puede estar vacío".to_string());
        }
        Ok(req)
    }
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct CommandResponse {
    pub protocol_version: String,
    pub request_id: String,
    pub status: CommandStatus,
    pub message: String,
    pub data: Option<Map<String, Value>>,
    pub latency_ms: f64,
}

impl CommandResponse {
    pub fn ok(
        request_id: impl Into<String>,
        message: impl Into<String>,
        data: Option<Map<String, Value>>,
        latency_ms: f64,
    ) -> Self {
        Self {
            protocol_version: PROTOCOL_VERSION.to_string(),
            request_id: request_id.into(),
            status: CommandStatus::Ok,
            message: message.into(),
            data,
            latency_ms,
        }
    }

    pub fn error(
        request_id: impl Into<String>,
        message: impl Into<String>,
        latency_ms: f64,
    ) -> Self {
        Self {
            protocol_version: PROTOCOL_VERSION.to_string(),
            request_id: request_id.into(),
            status: CommandStatus::Error,
            message: message.into(),
            data: None,
            latency_ms,
        }
    }

    pub fn denied(
        request_id: impl Into<String>,
        message: impl Into<String>,
        latency_ms: f64,
    ) -> Self {
        Self {
            protocol_version: PROTOCOL_VERSION.to_string(),
            request_id: request_id.into(),
            status: CommandStatus::Denied,
            message: message.into(),
            data: None,
            latency_ms,
        }
    }

    pub fn to_ndjson(&self) -> Result<String, serde_json::Error> {
        let json = serde_json::to_string(self)?;
        Ok(format!("{json}\n"))
    }
}
