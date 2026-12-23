from collections.abc import Iterator

import numpy as np
from numpy.typing import NDArray

from kaelix_brain.domain.audio import AudioConfig, AudioFrame
from kaelix_brain.domain.vad import VadConfig
from kaelix_brain.pipeline.segmenter import SpeechSegmenter


class FakeAudioInput:
    def __init__(self, total_frames: int, chunk_samples: int = 512) -> None:
        self._total_frames = total_frames
        self._chunk_samples = chunk_samples

    def stream(self) -> Iterator[AudioFrame]:
        for idx in range(self._total_frames):
            yield AudioFrame(
                samples=np.full(self._chunk_samples, float(idx), dtype=np.float32),
                timestamp_ms=idx * 32.0,
            )

    def close(self) -> None:
        pass


class FakeVad:
    def __init__(self, probs: list[float]) -> None:
        self._probs = probs
        self._idx = 0
        self.reset_count = 0

    def speech_probability(self, samples: NDArray[np.float32]) -> float:
        _ = samples
        prob = self._probs[self._idx]
        self._idx += 1
        return prob

    def reset(self) -> None:
        self.reset_count += 1


def test_emits_segment_with_pre_padding_on_valid_speech() -> None:
    probs = [0.1] * 4 + [0.9] * 10 + [0.1] * 16
    audio = FakeAudioInput(total_frames=len(probs))
    vad = FakeVad(probs)
    segmenter = SpeechSegmenter(audio, vad, AudioConfig(), VadConfig())

    segments = list(segmenter.segments())

    assert len(segments) == 1
    assert segments[0].sample_rate == 16_000
    assert segments[0].duration_ms > 400.0
    assert vad.reset_count == 1


def test_ignores_short_noise_burst() -> None:
    probs = [0.1] * 3 + [0.9] * 3 + [0.1] * 16
    audio = FakeAudioInput(total_frames=len(probs))
    vad = FakeVad(probs)
    segmenter = SpeechSegmenter(audio, vad, AudioConfig(), VadConfig())

    segments = list(segmenter.segments())

    assert segments == []
    assert vad.reset_count == 1
