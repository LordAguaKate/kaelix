from kaelix_brain.ipc.protocol import CommandRequest, CommandResponse, CommandStatus
from kaelix_brain.pipeline.action_router import (
    DENIED_VOICE_MESSAGE,
    ERROR_VOICE_MESSAGE,
    TOOLS_SYSTEM_PROMPT,
    ActionRouter,
)


class FakeBodyClient:
    def __init__(
        self,
        fail: bool = False,
        status: CommandStatus = "ok",
        message: str | None = None,
    ) -> None:
        self.fail = fail
        self.status = status
        self.message = message
        self.requests: list[CommandRequest] = []

    def send(self, request: CommandRequest) -> CommandResponse:
        self.requests.append(request)
        if self.fail:
            raise OSError("socket offline")
        return CommandResponse(
            request_id=request.request_id,
            status=self.status,
            message=self.message or f"Acción {request.action} ejecutada.",
            latency_ms=0.12,
        )

    def close(self) -> None:
        return None


def test_streams_normal_text_without_calling_body() -> None:
    client = FakeBodyClient()
    router = ActionRouter(client)

    output = list(router.process_stream(["Hola, ", "soy Kaelix."]))

    assert output == ["Hola, ", "soy Kaelix."]
    assert client.requests == []


def test_routes_valid_action_json_to_body_client() -> None:
    client = FakeBodyClient()
    router = ActionRouter(client)
    logged: list[str] = []

    tokens = ['{"action": ', '"open_app", ', '"params": {"app": "terminal"}}']
    output = list(
        router.process_stream(
            tokens,
            on_action=lambda req, res: logged.append(f"{req.action}:{res.status}"),
        )
    )

    assert output == ["Acción open_app ejecutada."]
    assert len(client.requests) == 1
    assert client.requests[0].action == "open_app"
    assert client.requests[0].params == {"app": "terminal"}
    assert logged == ["open_app:ok"]


def test_blocks_hallucinated_action_before_ipc() -> None:
    client = FakeBodyClient()
    router = ActionRouter(client)

    output = list(
        router.process_stream(['{"action": "run_shell", "params": {"cmd": "id"}}'])
    )

    assert output == [DENIED_VOICE_MESSAGE]
    assert client.requests == []


def test_humanizes_denied_and_error_responses_while_logging_technical_detail() -> None:
    denied_client = FakeBodyClient(
        status="denied",
        message="Parámetro 'command' inválido.",
    )
    logged_messages: list[str] = []
    router = ActionRouter(denied_client)

    denied_out = list(
        router.process_stream(
            ['{"action": "media_control", "params": {"command": "close"}}'],
            on_action=lambda _req, res: logged_messages.append(res.message),
        )
    )
    assert denied_out == [DENIED_VOICE_MESSAGE]
    assert logged_messages == ["Parámetro 'command' inválido."]

    error_client = FakeBodyClient(status="error", message="wpctl exit code 1")
    error_out = list(
        ActionRouter(error_client).process_stream(
            ['{"action": "media_control", "params": {"command": "mute"}}']
        )
    )
    assert error_out == [ERROR_VOICE_MESSAGE]


def test_handles_offline_daemon_gracefully() -> None:
    client = FakeBodyClient(fail=True)
    router = ActionRouter(client)

    output = list(router.process_stream(['{"action": "ping", "params": {}}']))

    assert output == ["El demonio del sistema no está activo en este momento."]

def test_extracts_json_ignoring_trailing_llm_text() -> None:
    client = FakeBodyClient()
    router = ActionRouter(client)

    tokens = [
        '{"action": "media_control", ',
        '"params": {"command": "volume_down", "step": 25}}',
        ".\nListo.",
    ]
    output = list(router.process_stream(tokens))

    assert output == ["Acción media_control ejecutada."]
    assert len(client.requests) == 1
    assert client.requests[0].action == "media_control"
    assert client.requests[0].params == {"command": "volume_down", "step": 25}


def test_reports_invalid_json_via_callback() -> None:
    client = FakeBodyClient()
    router = ActionRouter(client)
    broken_payloads: list[str] = []

    output = list(
        router.process_stream(
            ['{"action": "media_control", "params":'],
            on_parse_error=broken_payloads.append,
        )
    )

    assert output == ["No pude interpretar la acción solicitada."]
    assert broken_payloads == ['{"action": "media_control", "params":']
    assert client.requests == []

def test_routes_core_actions_and_hides_ping_from_prompt() -> None:
    assert '"action": "ping"' not in TOOLS_SYSTEM_PROMPT

    client = FakeBodyClient()
    router = ActionRouter(client)

    out_dt = list(
        router.process_stream(['{"action": "get_datetime", "params": {"field": "time"}}'])
    )
    out_url = list(
        router.process_stream(['{"action": "open_url", "params": {"query": "kaelix"}}'])
    )

    assert out_dt == ["Acción get_datetime ejecutada."]
    assert out_url == ["Acción open_url ejecutada."]
    assert [req.action for req in client.requests] == ["get_datetime", "open_url"]
