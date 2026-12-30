from pathlib import Path
from typing import Any

import numpy as np
import pytest
from numpy.typing import NDArray
from pydantic import ValidationError

from kaelix_brain.adapters.kokoro_tts import DEFAULT_SAMPLE_RATE, KokoroTtsAdapter
from kaelix_brain.adapters.tts_factory import build_tts_adapter
from kaelix_brain.domain.tts import KokoroTtsConfig


class FakeKokoroEngine:
    def __init__(self, sample_rate: int = DEFAULT_SAMPLE_RATE) -> None:
        self.sample_rate = sample_rate
        self.calls: list[dict[str, Any]] = []

    def create(
        self,
        text: str,
        voice: str,
        speed: float = 1.0,
        lang: str = "en-us",
    ) -> tuple[NDArray[Any], int]:
        self.calls.append({"text": text, "voice": voice, "speed": speed, "lang": lang})
        return np.array([0.1, -0.2, 0.3], dtype=np.float32), self.sample_rate


def test_kokoro_synthesizes_spanish_with_default_ef_dora_voice() -> None:
    engine = FakeKokoroEngine()
    adapter = KokoroTtsAdapter(
        model_path=Path("unused.onnx"),
        voices_path=Path("unused.bin"),
        engine=engine,
    )

    result = adapter.synthesize("  Hola, soy Kaelix.  ")

    assert result.sample_rate == DEFAULT_SAMPLE_RATE
    assert result.samples.dtype == np.float32
    assert len(result.samples) == 3
    assert result.latency_ms >= 0.0
    assert engine.calls == [
        {"text": "Hola, soy Kaelix.", "voice": "ef_dora", "speed": 1.0, "lang": "es"}
    ]


def test_kokoro_skips_blank_text() -> None:
    engine = FakeKokoroEngine()
    adapter = KokoroTtsAdapter(
        model_path=Path("unused.onnx"),
        voices_path=Path("unused.bin"),
        engine=engine,
    )

    result = adapter.synthesize("   ")

    assert result.samples.size == 0
    assert result.sample_rate == DEFAULT_SAMPLE_RATE
    assert result.latency_ms == 0.0
    assert engine.calls == []


def test_kokoro_raises_when_model_files_missing(tmp_path: Path) -> None:
    with pytest.raises(FileNotFoundError):
        KokoroTtsAdapter(
            model_path=tmp_path / "kokoro-v1.0.onnx",
            voices_path=tmp_path / "voices-v1.0.bin",
        )


def test_kokoro_config_validates_speed_bounds() -> None:
    with pytest.raises(ValidationError):
        KokoroTtsConfig(speed=0.2)
    with pytest.raises(ValidationError):
        KokoroTtsConfig(speed=2.5)


def test_tts_factory_rejects_unknown_engine_and_missing_explicit_kokoro(tmp_path: Path) -> None:
    with pytest.raises(ValueError):
        build_tts_adapter(tmp_path, engine="desconocido")

    with pytest.raises(FileNotFoundError):
        build_tts_adapter(tmp_path, engine="kokoro")
