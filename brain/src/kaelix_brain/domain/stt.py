from dataclasses import dataclass
from typing import Protocol

from pydantic import BaseModel, Field

from kaelix_brain.domain.vad import SpeechSegment


class SttConfig(BaseModel):
    """Configuración del motor de reconocimiento de voz (STT)."""

    model_size: str = Field(default="small", description="Modelo Whisper (tiny, base, small)")
    language: str = Field(default="es", description="Código ISO del idioma")
    device: str = Field(default="cpu", description="CPU para reservar VRAM al LLM")
    compute_type: str = Field(default="int8", description="Cuantización rápida en CPU")
    beam_size: int = Field(default=1, ge=1, description="1 = greedy (menor latencia)")
    cpu_threads: int = Field(default=6, ge=1, description="Núcleos físicos para inferencia")
    initial_prompt: str | None = Field(
        default="Kaelix.",
        description="Pista inicial para mejorar nombres propios como Kaelix",
    )


@dataclass(frozen=True, slots=True)
class TranscriptionResult:
    """Resultado estructurado de transcribir un segmento de voz."""

    text: str
    language: str
    latency_ms: float
    audio_duration_ms: float


class SttPort(Protocol):
    """Puerto hexagonal para motores de transcripción (Whisper, Moonshine, etc.)."""

    def transcribe(self, segment: SpeechSegment) -> TranscriptionResult: ...
