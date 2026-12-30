import importlib
import time
from pathlib import Path
from typing import Any, Protocol

import numpy as np
from numpy.typing import NDArray

from kaelix_brain.domain.tts import KokoroTtsConfig, SynthesizedAudio

DEFAULT_SAMPLE_RATE = 24_000


class _KokoroEngine(Protocol):
    def create(
        self,
        text: str,
        voice: str,
        speed: float = 1.0,
        lang: str = "en-us",
    ) -> tuple[NDArray[Any], int]: ...


class KokoroTtsAdapter:
    """Adaptador TTS neuronal local en CPU usando kokoro-onnx (24 kHz)."""

    def __init__(
        self,
        model_path: Path,
        voices_path: Path,
        config: KokoroTtsConfig | None = None,
        engine: _KokoroEngine | None = None,
    ) -> None:
        self._config = config or KokoroTtsConfig()
        if engine is not None:
            self._engine: _KokoroEngine = engine
            return

        if not model_path.exists():
            raise FileNotFoundError(f"Modelo Kokoro no encontrado: {model_path}")
        if not voices_path.exists():
            raise FileNotFoundError(f"Archivo de voces Kokoro no encontrado: {voices_path}")

        kokoro_mod = importlib.import_module("kokoro_onnx")
        self._engine = kokoro_mod.Kokoro(str(model_path), str(voices_path))

    def synthesize(self, text: str) -> SynthesizedAudio:
        cleaned = text.strip()
        if not cleaned:
            return SynthesizedAudio(
                samples=np.empty(0, dtype=np.float32),
                sample_rate=DEFAULT_SAMPLE_RATE,
                latency_ms=0.0,
            )

        start = time.perf_counter()
        raw_samples, sample_rate = self._engine.create(
            cleaned,
            voice=self._config.voice,
            speed=self._config.speed,
            lang=self._config.lang,
        )
        samples = np.asarray(raw_samples, dtype=np.float32)
        latency_ms = (time.perf_counter() - start) * 1000.0
        return SynthesizedAudio(
            samples=samples,
            sample_rate=sample_rate,
            latency_ms=latency_ms,
        )
