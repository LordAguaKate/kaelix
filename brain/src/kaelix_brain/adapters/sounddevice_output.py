import numpy as np
import sounddevice as sd

from kaelix_brain.domain.tts import SynthesizedAudio


class SoundDeviceOutput:
    """Adaptador de reproducción de audio multiplataforma (PipeWire / WASAPI)."""

    def __init__(
        self,
        device: int | str | None = None,
        pre_roll_ms: float = 120.0,
        post_roll_ms: float = 40.0,
    ) -> None:
        if pre_roll_ms < 0 or post_roll_ms < 0:
            raise ValueError("pre_roll_ms y post_roll_ms deben ser >= 0.")
        self._device = device
        self._pre_roll_ms = pre_roll_ms
        self._post_roll_ms = post_roll_ms

    def _prepare_samples(self, audio: SynthesizedAudio) -> np.ndarray:
        samples = audio.samples
        pre_frames = round(audio.sample_rate * (self._pre_roll_ms / 1000.0))
        post_frames = round(audio.sample_rate * (self._post_roll_ms / 1000.0))


        if pre_frames == 0 and post_frames == 0:
            return samples

        chunks: list[np.ndarray] = []
        if pre_frames > 0:
            shape = (pre_frames, *samples.shape[1:])
            chunks.append(np.zeros(shape, dtype=samples.dtype))
        chunks.append(samples)
        if post_frames > 0:
            shape = (post_frames, *samples.shape[1:])
            chunks.append(np.zeros(shape, dtype=samples.dtype))

        return np.concatenate(chunks, axis=0)

    def play(self, audio: SynthesizedAudio) -> None:
        if audio.samples.size == 0:
            return
        samples = self._prepare_samples(audio)
        sd.play(
            samples,
            samplerate=audio.sample_rate,
            device=self._device,
            blocking=True,
        )

    def stop(self) -> None:
        sd.stop()
