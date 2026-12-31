use std::collections::HashSet;
use std::fs;
use std::path::PathBuf;

use kaelix_body::application::dispatcher::CommandDispatcher;
use kaelix_body::domain::ports::{
    ActionOutput, AllowedApp, DatetimeField, MediaCommand, StatusMetric, SystemExecutor, WebTarget,
};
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

    fn system_status(&self, metric: StatusMetric) -> Result<ActionOutput, String> {
        Ok(ActionOutput {
            message: format!("Status OK: {metric:?}"),
            data: None,
        })
    }

    fn get_datetime(&self, field: DatetimeField) -> Result<ActionOutput, String> {
        Ok(ActionOutput {
            message: format!("Datetime OK: {field:?}"),
            data: None,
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

    fn open_url(&self, target: WebTarget) -> Result<ActionOutput, String> {
        Ok(ActionOutput {
            message: format!("URL OK: {}", target.to_url()),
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
        ActionName::SystemStatus,
        ActionName::GetDatetime,
        ActionName::MediaControl,
        ActionName::OpenApp,
        ActionName::OpenUrl,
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
fn media_control_supports_custom_step_set_and_get_volume() {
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

    let get_vol = dispatcher.handle_line(
        r#"{"protocol_version":"1.0","request_id":"m6","action":"media_control","params":{"command":"get_volume"}}"#,
    );
    assert_eq!(get_vol.status, CommandStatus::Ok);
    assert_eq!(get_vol.message, "Media OK: GetVolume");

    let out_of_range = dispatcher.handle_line(
        r#"{"protocol_version":"1.0","request_id":"m4","action":"media_control","params":{"command":"set_volume","level":150}}"#,
    );
    assert_eq!(out_of_range.status, CommandStatus::Denied);

    let zero_step = dispatcher.handle_line(
        r#"{"protocol_version":"1.0","request_id":"m5","action":"media_control","params":{"command":"volume_down","step":0}}"#,
    );
    assert_eq!(zero_step.status, CommandStatus::Denied);
}

#[test]
fn datetime_and_system_status_validate_parameters() {
    let dispatcher = CommandDispatcher::new(FakeExecutor);

    let time = dispatcher.handle_line(
        r#"{"protocol_version":"1.0","request_id":"d1","action":"get_datetime","params":{"field":"time"}}"#,
    );
    assert_eq!(time.status, CommandStatus::Ok);
    assert_eq!(time.message, "Datetime OK: Time");

    let default_dt = dispatcher.handle_line(
        r#"{"protocol_version":"1.0","request_id":"d2","action":"get_datetime","params":{}}"#,
    );
    assert_eq!(default_dt.status, CommandStatus::Ok);
    assert_eq!(default_dt.message, "Datetime OK: All");

    let bad_field = dispatcher.handle_line(
        r#"{"protocol_version":"1.0","request_id":"d3","action":"get_datetime","params":{"field":"century"}}"#,
    );
    assert_eq!(bad_field.status, CommandStatus::Denied);

    let battery = dispatcher.handle_line(
        r#"{"protocol_version":"1.0","request_id":"s1","action":"system_status","params":{"metric":"battery"}}"#,
    );
    assert_eq!(battery.status, CommandStatus::Ok);
    assert_eq!(battery.message, "Status OK: Battery");

    let bad_metric = dispatcher.handle_line(
        r#"{"protocol_version":"1.0","request_id":"s2","action":"system_status","params":{"metric":"gpu"}}"#,
    );
    assert_eq!(bad_metric.status, CommandStatus::Denied);
}

#[test]
fn open_url_allows_https_and_search_but_blocks_unsafe_schemes() {
    let dispatcher = CommandDispatcher::new(FakeExecutor);

    let yt = dispatcher.handle_line(
        r#"{"protocol_version":"1.0","request_id":"u1","action":"open_url","params":{"url":"https://www.youtube.com"}}"#,
    );
    assert_eq!(yt.status, CommandStatus::Ok);
    assert_eq!(yt.message, "URL OK: https://www.youtube.com");

    let search = dispatcher.handle_line(
        r#"{"protocol_version":"1.0","request_id":"u2","action":"open_url","params":{"query":"clima en México"}}"#,
    );
    assert_eq!(search.status, CommandStatus::Ok);
    assert_eq!(
        search.message,
        "URL OK: https://www.google.com/search?q=clima+en+M%C3%A9xico"
    );

    for (idx, bad_url) in [
        "file:///etc/passwd",
        "javascript:alert(1)",
        "http://insecure.example.com",
        "https://user@evil.example.com",
        "https://localhost/admin",
    ]
    .into_iter()
    .enumerate()
    {
        let payload = format!(
            r#"{{"protocol_version":"1.0","request_id":"bad{idx}","action":"open_url","params":{{"url":"{bad_url}"}}}}"#
        );
        let res = dispatcher.handle_line(&payload);
        assert_eq!(res.status, CommandStatus::Denied, "debe denegar {bad_url}");
    }
}
