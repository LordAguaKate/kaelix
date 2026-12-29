use std::collections::HashSet;
use std::fs;
use std::path::PathBuf;

use kaelix_body::application::dispatcher::CommandDispatcher;
use kaelix_body::domain::ports::{ActionOutput, AllowedApp, MediaCommand, SystemExecutor};
use kaelix_body::domain::protocol::{ActionName, CommandStatus};
use serde_json::{Map, Value};

struct FakeExecutor;

impl SystemExecutor for FakeExecutor {
    fn system_info(&self) -> Result<ActionOutput, String> {
        let mut data = Map::new();
        data.insert("os".to_string(), Value::String("linux".to_string()));
        Ok(ActionOutput {
            message: "Linux fake".to_string(),
            data: Some(data),
        })
    }

    fn media_control(&self, command: MediaCommand) -> Result<ActionOutput, String> {
        Ok(ActionOutput {
            message: format!("Media OK: {command:?}"),
            data: None,
        })
    }

    fn open_app(&self, app: AllowedApp) -> Result<ActionOutput, String> {
        Ok(ActionOutput {
            message: format!("App OK: {app:?}"),
            data: None,
        })
    }
}

#[test]
fn ping_and_whitelisted_actions_succeed() {
    let dispatcher = CommandDispatcher::new(FakeExecutor);

    let ping = dispatcher
        .handle_line(r#"{"protocol_version":"1.0","request_id":"r1","action":"ping","params":{}}"#);
    assert_eq!(ping.status, CommandStatus::Ok);
    assert_eq!(ping.message, "pong");

    let app = dispatcher.handle_line(
        r#"{"protocol_version":"1.0","request_id":"r2","action":"open_app","params":{"app":"terminal"}}"#,
    );
    assert_eq!(app.status, CommandStatus::Ok);
    assert_eq!(app.message, "App OK: Terminal");
}

#[test]
fn rejects_unlisted_action_and_unlisted_app() {
    let dispatcher = CommandDispatcher::new(FakeExecutor);

    let evil = dispatcher.handle_line(
        r#"{"protocol_version":"1.0","request_id":"r3","action":"run_shell","params":{"cmd":"rm -rf /"}}"#,
    );
    assert_eq!(evil.status, CommandStatus::Denied);

    let unknown_app = dispatcher.handle_line(
        r#"{"protocol_version":"1.0","request_id":"r4","action":"open_app","params":{"app":"bash"}}"#,
    );
    assert_eq!(unknown_app.status, CommandStatus::Denied);
}

#[test]
fn rust_enums_match_ipc_v1_schema() {
    let schema_path =
        PathBuf::from(env!("CARGO_MANIFEST_DIR")).join("../contracts/ipc_v1.schema.json");
    let raw = fs::read_to_string(schema_path).expect("debe existir contracts/ipc_v1.schema.json");
    let schema: Value = serde_json::from_str(&raw).expect("JSON Schema válido");

    let schema_actions: HashSet<String> = schema["$defs"]["ActionName"]["enum"]
        .as_array()
        .expect("ActionName enum")
        .iter()
        .map(|v| v.as_str().expect("string").to_string())
        .collect();

    let rust_actions: HashSet<String> = [
        ActionName::Ping,
        ActionName::SystemInfo,
        ActionName::MediaControl,
        ActionName::OpenApp,
    ]
    .into_iter()
    .map(|a| {
        serde_json::to_value(a)
            .expect("serialize")
            .as_str()
            .expect("str")
            .to_string()
    })
    .collect();

    assert_eq!(schema_actions, rust_actions);
}

#[test]
fn media_control_supports_custom_step_and_set_volume_bounds() {
    let dispatcher = CommandDispatcher::new(FakeExecutor);

    let default_up = dispatcher.handle_line(
        r#"{"protocol_version":"1.0","request_id":"m1","action":"media_control","params":{"command":"volume_up"}}"#,
    );
    assert_eq!(default_up.status, CommandStatus::Ok);
    assert_eq!(default_up.message, "Media OK: VolumeUp(5)");

    let custom_up = dispatcher.handle_line(
        r#"{"protocol_version":"1.0","request_id":"m2","action":"media_control","params":{"command":"volume_up","step":15}}"#,
    );
    assert_eq!(custom_up.status, CommandStatus::Ok);
    assert_eq!(custom_up.message, "Media OK: VolumeUp(15)");

    let exact_level = dispatcher.handle_line(
        r#"{"protocol_version":"1.0","request_id":"m3","action":"media_control","params":{"command":"set_volume","level":50}}"#,
    );
    assert_eq!(exact_level.status, CommandStatus::Ok);
    assert_eq!(exact_level.message, "Media OK: SetVolume(50)");

    let out_of_range = dispatcher.handle_line(
        r#"{"protocol_version":"1.0","request_id":"m4","action":"media_control","params":{"command":"set_volume","level":150}}"#,
    );
    assert_eq!(out_of_range.status, CommandStatus::Denied);

    let zero_step = dispatcher.handle_line(
        r#"{"protocol_version":"1.0","request_id":"m5","action":"media_control","params":{"command":"volume_down","step":0}}"#,
    );
    assert_eq!(zero_step.status, CommandStatus::Denied);
}
