from collections.abc import Iterator

import numpy as np

from kaelix_brain.domain.stt import TranscriptionResult
from kaelix_brain.domain.vad import SpeechSegment
from kaelix_brain.pipeline.listener import VoiceListener


class FakeSegmenter:
    def __init__(self, segments: list[SpeechSegment]) -> None:
        self._segments = segments

    def segments(self) -> Iterator[SpeechSegment]:
        yield from self._segments


class FakeStt:
    def __init__(self, texts: list[str]) -> None:
        self._texts = texts
        self._idx = 0

    def transcribe(self, segment: SpeechSegment) -> TranscriptionResult:
        text = self._texts[self._idx]
        self._idx += 1
        return TranscriptionResult(
            text=text,
            language="es",
            latency_ms=120.0,
            audio_duration_ms=segment.duration_ms,
        )


def test_listener_filters_empty_transcriptions() -> None:
    dummy_audio = np.zeros(512, dtype=np.float32)
    seg1 = SpeechSegment(audio=dummy_audio, sample_rate=16_000, duration_ms=500.0)
    seg2 = SpeechSegment(audio=dummy_audio, sample_rate=16_000, duration_ms=800.0)

    segmenter = FakeSegmenter([seg1, seg2])
    stt = FakeStt(["", "hola kaelix"])
    listener = VoiceListener(segmenter, stt)

    results = list(listener.listen())

    assert len(results) == 1
    assert results[0].text == "hola kaelix"
