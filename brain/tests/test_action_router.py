from kaelix_brain.ipc.protocol import CommandRequest, CommandResponse
from kaelix_brain.pipeline.action_router import ActionRouter


class FakeBodyClient:
    def __init__(self, fail: bool = False) -> None:
        self.fail = fail
        self.requests: list[CommandRequest] = []

    def send(self, request: CommandRequest) -> CommandResponse:
        self.requests.append(request)
        if self.fail:
            raise OSError("socket offline")
        return CommandResponse(
            request_id=request.request_id,
            status="ok",
            message=f"Acción {request.action} ejecutada.",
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

    assert output == ["Esa acción no está permitida por seguridad."]
    assert client.requests == []


def test_handles_offline_daemon_gracefully() -> None:
    client = FakeBodyClient(fail=True)
    router = ActionRouter(client)

    output = list(router.process_stream(['{"action": "ping", "params": {}}']))

    assert output == ["El demonio del sistema no está activo en este momento."]
