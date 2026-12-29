from typing import Any

import numpy as np
import pytest

from kaelix_brain.adapters import sounddevice_output
from kaelix_brain.adapters.sounddevice_output import SoundDeviceOutput
from kaelix_brain.domain.tts import SynthesizedAudio


def test_play_prepends_pre_roll_and_post_roll_silence(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    captured: dict[str, Any] = {}

    def fake_play(
        samples: np.ndarray,
        samplerate: int,
        device: int | str | None,
        blocking: bool,
    ) -> None:
        captured["samples"] = samples
        captured["samplerate"] = samplerate
        captured["device"] = device
        captured["blocking"] = blocking

    monkeypatch.setattr(sounddevice_output.sd, "play", fake_play)

    signal = np.array([0.5, -0.5, 0.25], dtype=np.float32)
    audio = SynthesizedAudio(samples=signal, sample_rate=1000, latency_ms=0.0)

    output = SoundDeviceOutput(pre_roll_ms=10.0, post_roll_ms=5.0)
    output.play(audio)

    played = captured["samples"]
    assert played.dtype == np.float32
    assert len(played) == 10 + 3 + 5
    assert np.all(played[:10] == 0.0)
    assert np.array_equal(played[10:13], signal)
    assert np.all(played[13:] == 0.0)
    assert captured["samplerate"] == 1000
    assert captured["blocking"] is True


def test_play_skips_empty_audio(monkeypatch: pytest.MonkeyPatch) -> None:
    called = False

    def fake_play(*_args: Any, **_kwargs: Any) -> None:
        nonlocal called
        called = True

    monkeypatch.setattr(sounddevice_output.sd, "play", fake_play)

    audio = SynthesizedAudio(
        samples=np.array([], dtype=np.float32),
        sample_rate=22050,
        latency_ms=0.0,
    )
    SoundDeviceOutput().play(audio)

    assert not called


def test_rejects_negative_padding() -> None:
    with pytest.raises(ValueError):
        SoundDeviceOutput(pre_roll_ms=-1.0)
