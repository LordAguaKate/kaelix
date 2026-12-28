import socket
import threading
from pathlib import Path

import pytest

from kaelix_brain.ipc.protocol import CommandRequest, CommandResponse
from kaelix_brain.ipc.unix_client import UnixSocketBodyClient


@pytest.mark.skipif(
    not hasattr(socket, "AF_UNIX"),
    reason="Requiere soporte de Unix Domain Sockets",
)
def test_unix_socket_client_ndjson_roundtrip(tmp_path: Path) -> None:
    sock_path = tmp_path / "k.sock"
    server = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    server.bind(str(sock_path))
    server.listen(1)

    def serve_once() -> None:
        conn, _ = server.accept()
        with conn:
            raw = conn.makefile("rb").readline()
            req = CommandRequest.from_ndjson(raw)
            resp = CommandResponse(
                request_id=req.request_id,
                status="ok",
                message="pong",
                data={"service": "test"},
                latency_ms=0.05,
            )
            conn.sendall(resp.to_ndjson())
        server.close()

    worker = threading.Thread(target=serve_once, daemon=True)
    worker.start()

    client = UnixSocketBodyClient(socket_path=sock_path, timeout=2.0)
    response = client.send(CommandRequest(action="ping"))
    worker.join(timeout=2.0)

    assert response.status == "ok"
    assert response.message == "pong"
    assert response.data == {"service": "test"}
