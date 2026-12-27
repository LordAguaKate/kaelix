import json
from pathlib import Path
from typing import get_args

import pytest
from pydantic import ValidationError

from kaelix_brain.ipc.protocol import (
    ActionName,
    CommandRequest,
    CommandResponse,
    CommandStatus,
)


def test_command_request_ndjson_roundtrip() -> None:
    req = CommandRequest(action="open_app", params={"app": "terminal"})
    wire = req.to_ndjson()

    assert wire.endswith(b"\n")
    restored = CommandRequest.from_ndjson(wire)
    assert restored == req


def test_command_response_ndjson_roundtrip() -> None:
    res = CommandResponse(
        request_id="abc123",
        status="ok",
        message="Terminal abierta.",
        data={"pid": 4242},
        latency_ms=3.5,
    )
    wire = res.to_ndjson()

    assert wire.endswith(b"\n")
    restored = CommandResponse.from_ndjson(wire)
    assert restored == res


def test_rejects_unlisted_action_and_extra_fields() -> None:
    with pytest.raises(ValidationError):
        CommandRequest.from_ndjson(
            '{"protocol_version":"1.0","request_id":"1","action":"run_shell","params":{}}'
        )

    with pytest.raises(ValidationError):
        CommandRequest.from_ndjson(
            '{"protocol_version":"1.0","request_id":"1","action":"ping","params":{},"evil":true}'
        )


def test_schema_matches_python_contract_enums() -> None:
    schema_path = Path(__file__).resolve().parents[2] / "contracts" / "ipc_v1.schema.json"
    schema = json.loads(schema_path.read_text(encoding="utf-8"))

    schema_actions = set(schema["$defs"]["ActionName"]["enum"])
    schema_statuses = set(schema["$defs"]["CommandStatus"]["enum"])

    assert schema_actions == set(get_args(ActionName))
    assert schema_statuses == set(get_args(CommandStatus))
