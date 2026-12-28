import os
import socket
from pathlib import Path

from kaelix_brain.ipc.protocol import CommandRequest, CommandResponse


def default_socket_path() -> Path:
    custom = os.environ.get("KAELIX_IPC_SOCKET", "").strip()
    if custom:
        return Path(custom)
    runtime_dir = os.environ.get("XDG_RUNTIME_DIR", "").strip()
    if runtime_dir:
        return Path(runtime_dir) / "kaelix.sock"
    return Path("/tmp/kaelix.sock")


class UnixSocketBodyClient:
    """Adaptador IPC NDJSON sobre Unix Domain Socket hacia kaelix-body."""

    def __init__(
        self,
        socket_path: Path | None = None,
        timeout: float = 2.0,
    ) -> None:
        self._socket_path = socket_path or default_socket_path()
        self._timeout = timeout

    @property
    def socket_path(self) -> Path:
        return self._socket_path

    def send(self, request: CommandRequest) -> CommandResponse:
        if not hasattr(socket, "AF_UNIX"):
            raise OSError("Unix Domain Sockets no soportados en esta plataforma.")

        with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as sock:
            sock.settimeout(self._timeout)
            sock.connect(str(self._socket_path))
            sock.sendall(request.to_ndjson())
            with sock.makefile("rb") as reader:
                raw_line = reader.readline()

        if not raw_line:
            raise OSError("Conexión IPC cerrada sin respuesta de kaelix-body.")
        return CommandResponse.from_ndjson(raw_line)

    def close(self) -> None:
        return None
