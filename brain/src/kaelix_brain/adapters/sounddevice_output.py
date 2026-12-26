import sounddevice as sd

from kaelix_brain.domain.tts import SynthesizedAudio


class SoundDeviceOutput:
    """Adaptador de reproducción de audio multiplataforma (PipeWire / WASAPI)."""

    def __init__(self, device: int | str | None = None) -> None:
        self._device = device

    def play(self, audio: SynthesizedAudio) -> None:
        if audio.samples.size == 0:
            return
        sd.play(
            audio.samples,
            samplerate=audio.sample_rate,
            device=self._device,
            blocking=True,
        )

    def stop(self) -> None:
        sd.stop()
