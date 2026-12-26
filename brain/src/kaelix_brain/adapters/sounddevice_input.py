from collections.abc import Iterator
from queue import Empty, Full, Queue
from typing import Any

import numpy as np
import sounddevice as sd
from numpy.typing import NDArray

from kaelix_brain.domain.audio import AudioConfig, AudioFrame


class SoundDeviceInput:
    """Adaptador de captura de micrófono multiplataforma (PipeWire / WASAPI)."""

    def __init__(self, config: AudioConfig | None = None, max_queue_frames: int = 128) -> None:
        self._config = config or AudioConfig()
        self._queue: Queue[AudioFrame] = Queue(maxsize=max_queue_frames)
        self._stream: sd.InputStream | None = None
        self._running = False
        self._muted = False

    def _callback(
        self,
        indata: NDArray[np.float32],
        frames: int,
        time_info: Any,
        status: sd.CallbackFlags,
    ) -> None:
        _ = (frames, status)
        if self._muted:
            return

        frame = AudioFrame(
            samples=indata[:, 0].copy(),
            timestamp_ms=float(time_info.inputBufferAdcTime) * 1000.0,
        )
        try:
            self._queue.put_nowait(frame)
        except Full:
            try:
                self._queue.get_nowait()
                self._queue.put_nowait(frame)
            except (Empty, Full):
                pass

    def stream(self) -> Iterator[AudioFrame]:
        self._running = True
        self._stream = sd.InputStream(
            samplerate=self._config.sample_rate,
            channels=self._config.channels,
            blocksize=self._config.chunk_samples,
            dtype="float32",
            device=self._config.device,
            callback=self._callback,
        )
        with self._stream:
            while self._running:
                try:
                    yield self._queue.get(timeout=0.1)
                except Empty:
                    continue

    def close(self) -> None:
        self._running = False
        if self._stream is not None:
            self._stream.close()
            self._stream = None

    def set_muted(self, muted: bool) -> None:
        self._muted = muted
        while not self._queue.empty():
            try:
                self._queue.get_nowait()
            except Empty:
                break
