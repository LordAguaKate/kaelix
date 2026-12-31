use std::time::Instant;

use serde_json::{Map, Value};

use crate::domain::ports::{
    ActionOutput, AllowedApp, DatetimeField, MediaCommand, StatusMetric, SystemExecutor, WebTarget,
};
use crate::domain::protocol::{ActionName, CommandRequest, CommandResponse};

pub struct CommandDispatcher<E: SystemExecutor> {
    executor: E,
}

impl<E: SystemExecutor> CommandDispatcher<E> {
    pub fn new(executor: E) -> Self {
        Self { executor }
    }

    pub fn handle_line(&self, raw_line: &str) -> CommandResponse {
        let start = Instant::now();
        let request = match CommandRequest::from_ndjson(raw_line) {
            Ok(req) => req,
            Err(err) => {
                return CommandResponse::denied(
                    "unknown",
                    format!("Solicitud rechazada por el contrato: {err}"),
                    elapsed_ms(start),
                );
            }
        };

        self.dispatch(&request, start)
    }

    fn dispatch(&self, req: &CommandRequest, start: Instant) -> CommandResponse {
        match req.action {
            ActionName::Ping => {
                let mut data = Map::new();
                data.insert(
                    "service".to_string(),
                    Value::String("kaelix-body".to_string()),
                );
                data.insert(
                    "version".to_string(),
                    Value::String(env!("CARGO_PKG_VERSION").to_string()),
                );
                CommandResponse::ok(&req.request_id, "pong", Some(data), elapsed_ms(start))
            }
            ActionName::SystemInfo => {
                map_result(&req.request_id, self.executor.system_info(), start)
            }
            ActionName::SystemStatus => match StatusMetric::from_params(&req.params) {
                Ok(metric) => {
                    map_result(&req.request_id, self.executor.system_status(metric), start)
                }
                Err(reason) => CommandResponse::denied(&req.request_id, reason, elapsed_ms(start)),
            },
            ActionName::GetDatetime => match DatetimeField::from_params(&req.params) {
                Ok(field) => map_result(&req.request_id, self.executor.get_datetime(field), start),
                Err(reason) => CommandResponse::denied(&req.request_id, reason, elapsed_ms(start)),
            },
            ActionName::MediaControl => match MediaCommand::from_params(&req.params) {
                Ok(command) => {
                    map_result(&req.request_id, self.executor.media_control(command), start)
                }
                Err(reason) => CommandResponse::denied(&req.request_id, reason, elapsed_ms(start)),
            },
            ActionName::OpenApp => {
                let raw_app = req.params.get("app").and_then(Value::as_str);
                let Some(app) = raw_app.and_then(AllowedApp::parse) else {
                    return CommandResponse::denied(
                        &req.request_id,
                        "Aplicación no autorizada en la lista blanca.",
                        elapsed_ms(start),
                    );
                };
                map_result(&req.request_id, self.executor.open_app(app), start)
            }
            ActionName::OpenUrl => match WebTarget::from_params(&req.params) {
                Ok(target) => map_result(&req.request_id, self.executor.open_url(target), start),
                Err(reason) => CommandResponse::denied(&req.request_id, reason, elapsed_ms(start)),
            },
        }
    }
}

fn map_result(
    request_id: &str,
    result: Result<ActionOutput, String>,
    start: Instant,
) -> CommandResponse {
    match result {
        Ok(out) => CommandResponse::ok(request_id, out.message, out.data, elapsed_ms(start)),
        Err(err) => CommandResponse::error(request_id, err, elapsed_ms(start)),
    }
}

fn elapsed_ms(start: Instant) -> f64 {
    start.elapsed().as_secs_f64() * 1000.0
}
