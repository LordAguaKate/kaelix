import math
from collections import deque
from collections.abc import Iterator

import numpy as np
from numpy.typing import NDArray

from kaelix_brain.domain.audio import AudioConfig, AudioInputPort
from kaelix_brain.domain.vad import SpeechSegment, VadConfig, VadPort


class SpeechSegmenter:
    """Agrupa frames de audio en eventos SpeechSegment usando un puerto VAD."""

    _TRAILING_SILENCE_KEEP_FRAMES = 3

    def __init__(
        self,
        audio_input: AudioInputPort,
        vad: VadPort,
        audio_config: AudioConfig | None = None,
        vad_config: VadConfig | None = None,
        max_speech_ms: int = 15_000,
    ) -> None:
        self._audio = audio_input
        self._vad = vad
        self._audio_config = audio_config or AudioConfig()
        self._vad_config = vad_config or VadConfig()

        frame_ms = (self._audio_config.chunk_samples / self._audio_config.sample_rate) * 1000.0
        self._pre_pad_frames = max(0, round(self._vad_config.pre_speech_pad_ms / frame_ms))
        self._min_speech_frames = max(1, math.ceil(self._vad_config.min_speech_ms / frame_ms))
        self._min_silence_frames = max(1, math.ceil(self._vad_config.min_silence_ms / frame_ms))
        self._max_speech_frames = max(1, math.ceil(max_speech_ms / frame_ms))

    def segments(self) -> Iterator[SpeechSegment]:
        pre_buffer: deque[NDArray[np.float32]] = deque(maxlen=self._pre_pad_frames)
        speech_buffer: list[NDArray[np.float32]] = []
        in_speech = False
        speech_frames = 0
        silence_frames = 0

        for frame in self._audio.stream():
            prob = self._vad.speech_probability(frame.samples)
            is_speech = prob >= self._vad_config.threshold

            if not in_speech:
                if is_speech:
                    in_speech = True
                    speech_buffer = list(pre_buffer)
                    speech_buffer.append(frame.samples)
                    pre_buffer.clear()
                    speech_frames = 1
                    silence_frames = 0
                else:
                    pre_buffer.append(frame.samples)
                continue

            speech_buffer.append(frame.samples)
            if is_speech:
                speech_frames += 1
                silence_frames = 0
            else:
                silence_frames += 1

            reached_silence = silence_frames >= self._min_silence_frames
            reached_max = len(speech_buffer) >= self._max_speech_frames

            if reached_silence or reached_max:
                segment: SpeechSegment | None = None
                if speech_frames >= self._min_speech_frames:
                    trim = (
                        max(0, silence_frames - self._TRAILING_SILENCE_KEEP_FRAMES)
                        if reached_silence
                        else 0
                    )
                    valid_chunks = speech_buffer[:-trim] if trim > 0 else speech_buffer
                    audio = np.concatenate(valid_chunks)
                    duration_ms = (audio.size / self._audio_config.sample_rate) * 1000.0
                    segment = SpeechSegment(
                        audio=audio,
                        sample_rate=self._audio_config.sample_rate,
                        duration_ms=duration_ms,
                    )

                in_speech = False
                speech_buffer = []
                speech_frames = 0
                silence_frames = 0
                self._vad.reset()

                if segment is not None:
                    yield segment
