from collections.abc import Iterator, Sequence
from dataclasses import dataclass
from typing import Literal, Protocol

from pydantic import BaseModel, Field

Role = Literal["system", "user", "assistant"]

DEFAULT_SYSTEM_PROMPT = (
    "Eres Kaelix, un asistente de voz local en español. "
    "Responde de forma clara, natural y breve (máximo 2 o 3 frases). "
    "No uses listas con asteriscos ni formato Markdown porque "
    "tus respuestas se leerán en voz alta."
)


class LlmConfig(BaseModel):
    """Configuración del cliente LLM local compatible con OpenAI (llama-server)."""

    base_url: str = Field(default="http://127.0.0.1:8080")
    model: str = Field(default="local")
    system_prompt: str = Field(default=DEFAULT_SYSTEM_PROMPT)
    temperature: float = Field(default=0.4, ge=0.0, le=2.0)
    max_tokens: int = Field(default=160, ge=16, le=2048)
    timeout_s: float = Field(default=30.0, gt=0.0)


@dataclass(frozen=True, slots=True)
class ChatMessage:
    """Mensaje individual dentro del historial conversacional."""

    role: Role
    content: str


class LlmPort(Protocol):
    """Puerto hexagonal para generar respuestas en streaming token por token."""

    def stream_chat(self, messages: Sequence[ChatMessage]) -> Iterator[str]: ...

    def close(self) -> None: ...
