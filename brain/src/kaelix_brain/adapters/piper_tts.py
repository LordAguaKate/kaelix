import time
from pathlib import Path

import numpy as np
from numpy.typing import NDArray
from piper_tts.config import SynthesisConfig
from piper_tts.voice import PiperVoice

from kaelix_brain.domain.tts import SynthesizedAudio, TtsConfig


class PiperTtsAdapter:
    """Adaptador TTS local en CPU usando piper-tts (ONNX)."""

    def __init__(
        self,
        model_path: Path,
        config: TtsConfig | None = None,
    ) -> None:
        if not model_path.exists():
            raise FileNotFoundError(f"Modelo TTS no encontrado: {model_path}")
        config_path = Path(f"{model_path}.json")
        if not config_path.exists():
            raise FileNotFoundError(f"Config TTS no encontrada: {config_path}")

        self._config = config or TtsConfig()
        self._voice = PiperVoice.load(str(model_path))
        self._syn_config = SynthesisConfig(
            length_scale=self._config.length_scale,
            noise_scale=self._config.noise_scale,
            noise_w_scale=self._config.noise_w_scale,
        )

    def synthesize(self, text: str) -> SynthesizedAudio:
        cleaned = text.strip()
        if not cleaned:
            return SynthesizedAudio(
                samples=np.empty(0, dtype=np.float32),
                sample_rate=self._voice.config.sample_rate,
                latency_ms=0.0,
            )

        start = time.perf_counter()
        parts: list[NDArray[np.float32]] = []
        sample_rate = self._voice.config.sample_rate
        for chunk in self._voice.synthesize(cleaned, syn_config=self._syn_config):
            sample_rate = chunk.sample_rate
            parts.append(np.asarray(chunk.audio_float_array, dtype=np.float32))

        samples = np.concatenate(parts) if parts else np.empty(0, dtype=np.float32)
        latency_ms = (time.perf_counter() - start) * 1000.0
        return SynthesizedAudio(
            samples=samples,
            sample_rate=sample_rate,
            latency_ms=latency_ms,
        )
