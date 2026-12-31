import uuid
from typing import Any, Literal, Protocol

from pydantic import BaseModel, ConfigDict, Field

PROTOCOL_VERSION = "1.0"

ActionName = Literal[
    "ping",
    "system_info",
    "system_status",
    "get_datetime",
    "media_control",
    "open_app",
    "open_url",
]
CommandStatus = Literal["ok", "error", "denied"]


class CommandRequest(BaseModel):
    """Solicitud estructurada enviada desde brain hacia body por IPC."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    protocol_version: Literal["1.0"] = PROTOCOL_VERSION
    request_id: str = Field(default_factory=lambda: uuid.uuid4().hex, min_length=1)
    action: ActionName
    params: dict[str, Any] = Field(default_factory=dict)

    def to_ndjson(self) -> bytes:
        return (self.model_dump_json() + "\n").encode("utf-8")

    @classmethod
    def from_ndjson(cls, raw: bytes | str) -> "CommandRequest":
        text = raw.decode("utf-8") if isinstance(raw, bytes) else raw
        return cls.model_validate_json(text.strip())


class CommandResponse(BaseModel):
    """Respuesta devuelta por body hacia brain tras ejecutar o denegar una acción."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    protocol_version: Literal["1.0"] = PROTOCOL_VERSION
    request_id: str = Field(min_length=1)
    status: CommandStatus
    message: str
    data: dict[str, Any] | None = None
    latency_ms: float = Field(ge=0.0)

    def to_ndjson(self) -> bytes:
        return (self.model_dump_json() + "\n").encode("utf-8")

    @classmethod
    def from_ndjson(cls, raw: bytes | str) -> "CommandResponse":
        text = raw.decode("utf-8") if isinstance(raw, bytes) else raw
        return cls.model_validate_json(text.strip())


class BodyClientPort(Protocol):
    """Puerto hexagonal para enviar comandos al demonio Rust por IPC."""

    def send(self, request: CommandRequest) -> CommandResponse: ...

    def close(self) -> None: ...
