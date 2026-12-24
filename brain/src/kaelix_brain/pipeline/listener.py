from collections.abc import Iterator
from typing import Protocol

from kaelix_brain.domain.stt import SttPort, TranscriptionResult
from kaelix_brain.domain.vad import SpeechSegment


class SegmentStreamPort(Protocol):
    """Fuente de segmentos de voz listos para transcribir."""

    def segments(self) -> Iterator[SpeechSegment]: ...


class VoiceListener:
    """Conecta la segmentación VAD con el puerto STT y emite frases transcritas."""

    def __init__(self, segmenter: SegmentStreamPort, stt: SttPort) -> None:
        self._segmenter = segmenter
        self._stt = stt

    def listen(self) -> Iterator[TranscriptionResult]:
        for segment in self._segmenter.segments():
            result = self._stt.transcribe(segment)
            if result.text:
                yield result
