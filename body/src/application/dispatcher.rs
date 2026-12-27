use std::time::Instant;

use serde_json::{Map, Value};

use crate::domain::ports::{ActionOutput, AllowedApp, MediaCommand, SystemExecutor};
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
            ActionName::MediaControl => {
                let raw_cmd = req.params.get("command").and_then(Value::as_str);
                let Some(command) = raw_cmd.and_then(MediaCommand::parse) else {
                    return CommandResponse::denied(
                        &req.request_id,
                        "Parámetro 'command' inválido o fuera de la lista blanca.",
                        elapsed_ms(start),
                    );
                };
                map_result(&req.request_id, self.executor.media_control(command), start)
            }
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
