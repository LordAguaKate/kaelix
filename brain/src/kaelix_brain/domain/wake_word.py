from dataclasses import dataclass

from pydantic import BaseModel, Field

DEFAULT_WAKE_PHRASES: list[str] = [
    "oye kaelix",
    "hey kaelix",
    "hola kaelix",
    "kaelix",
    "caelix",
    "kelix",
    "kalix",
]

DEFAULT_SLEEP_PHRASES: list[str] = [
    "descansa",
    "modo espera",
    "vete a dormir",
    "hasta luego",
    "eso es todo",
]


class WakeWordConfig(BaseModel):
    """Configuración del filtro de palabra de activación y ventana activa."""

    enabled: bool = Field(
        default=True,
        description="Si es False, responde a cualquier frase sin esperar palabra clave.",
    )
    phrases: list[str] = Field(
        default_factory=lambda: list(DEFAULT_WAKE_PHRASES),
        min_length=1,
        description="Frases y alias fonéticos aceptados al inicio de una orden.",
    )
    sleep_phrases: list[str] = Field(
        default_factory=lambda: list(DEFAULT_SLEEP_PHRASES),
        description="Frases que cierran la ventana activa y regresan al modo espera.",
    )
    active_window_sec: float = Field(
        default=15.0,
        ge=0.0,
        le=300.0,
        description="Segundos de conversación continua tras activarse (0 exige repetirla).",
    )
    ack_message: str = Field(
        default="Sí, te escucho.",
        min_length=1,
        description="Respuesta breve cuando el usuario solo pronuncia la palabra de activación.",
    )
    sleep_ack_message: str = Field(
        default="De acuerdo, quedo en modo espera.",
        min_length=1,
        description="Respuesta breve cuando el usuario envía a Kaelix a modo espera.",
    )


@dataclass(frozen=True, slots=True)
class WakeDecision:
    """Resultado de evaluar una transcripción contra la puerta de activación."""

    should_respond: bool
    text: str
    triggered_by_wake_word: bool
    needs_ack_only: bool
    entered_sleep: bool = False
