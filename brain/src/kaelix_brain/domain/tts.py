from dataclasses import dataclass
from typing import Protocol

import numpy as np
from numpy.typing import NDArray
from pydantic import BaseModel, Field


class TtsConfig(BaseModel):
    """Configuración del motor de síntesis de voz (TTS)."""

    length_scale: float = Field(
        default=1.0,
        gt=0.2,
        le=2.0,
        description="Velocidad del habla (< 1.0 más rápido, > 1.0 más lento)",
    )
    noise_scale: float = Field(default=0.667, ge=0.0, le=1.0)
    noise_w_scale: float = Field(default=0.8, ge=0.0, le=1.0)


@dataclass(frozen=True, slots=True)
class SynthesizedAudio:
    """Audio sintetizado en mono float32 en rango [-1.0, 1.0]."""

    samples: NDArray[np.float32]
    sample_rate: int
    latency_ms: float


class TtsPort(Protocol):
    """Puerto hexagonal para motores de texto a voz (Piper, Kokoro, etc.)."""

    def synthesize(self, text: str) -> SynthesizedAudio: ...


class AudioOutputPort(Protocol):
    """Puerto hexagonal para reproducir audio sintetizado en los altavoces."""

    def play(self, audio: SynthesizedAudio) -> None: ...

    def stop(self) -> None: ...
