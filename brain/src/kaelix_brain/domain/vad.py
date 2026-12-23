from dataclasses import dataclass
from typing import Protocol

import numpy as np
from numpy.typing import NDArray
from pydantic import BaseModel, Field


class VadConfig(BaseModel):
    """Parámetros del detector de actividad de voz (VAD)."""

    threshold: float = Field(default=0.5, ge=0.0, le=1.0)
    min_silence_ms: int = Field(default=500, ge=100)
    min_speech_ms: int = Field(default=250, ge=64)
    pre_speech_pad_ms: int = Field(default=160, ge=0)


@dataclass(frozen=True, slots=True)
class SpeechSegment:
    """Evento emitido cuando el usuario termina una frase completa."""

    audio: NDArray[np.float32]
    sample_rate: int
    duration_ms: float


class VadPort(Protocol):
    """Puerto hexagonal para evaluar probabilidad de voz en un frame."""

    def speech_probability(self, samples: NDArray[np.float32]) -> float: ...

    def reset(self) -> None: ...
