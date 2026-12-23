from collections.abc import Iterator
from dataclasses import dataclass
from typing import Protocol

import numpy as np
from numpy.typing import NDArray
from pydantic import BaseModel, Field


class AudioConfig(BaseModel):
    """Configuración inmutable de captura para el pipeline de voz."""

    sample_rate: int = Field(default=16_000, description="Frecuencia en Hz (requerida por VAD/STT)")
    channels: int = Field(default=1, description="Audio mono")
    chunk_samples: int = Field(
        default=512,
        description="512 muestras a 16 kHz = 32 ms por frame (tamaño nativo de Silero VAD)",
    )
    device: int | str | None = Field(
        default=None,
        description=(
            "None usa el dispositivo predeterminado del SO " 
            "(PipeWire en Linux / WASAPI en Windows)"
            ),
    )


@dataclass(frozen=True, slots=True)
class AudioFrame:
    """Bloque crudo de audio capturado en float32 en rango [-1.0, 1.0]."""

    samples: NDArray[np.float32]
    timestamp_ms: float


class AudioInputPort(Protocol):
    """Puerto hexagonal para cualquier fuente de audio (micrófono real, archivo WAV o mock)."""

    def stream(self) -> Iterator[AudioFrame]: ...

    def close(self) -> None: ...
