import numpy as np

from kaelix_brain.domain.tts import SynthesizedAudio
from kaelix_brain.pipeline.speaker import VoiceSpeaker


class FakeTts:
    def __init__(self) -> None:
        self.spoken_texts: list[str] = []

    def synthesize(self, text: str) -> SynthesizedAudio:
        self.spoken_texts.append(text)
        return SynthesizedAudio(
            samples=np.ones(160, dtype=np.float32),
            sample_rate=22_050,
            latency_ms=45.0,
        )


class FakeAudioOutput:
    def __init__(self) -> None:
        self.played_chunks: int = 0
        self.stopped: bool = False

    def play(self, audio: SynthesizedAudio) -> None:
        if audio.samples.size > 0:
            self.played_chunks += 1

    def stop(self) -> None:
        self.stopped = True


def test_speaker_synthesizes_and_plays_each_sentence() -> None:
    tts = FakeTts()
    output = FakeAudioOutput()
    speaker = VoiceSpeaker(tts, output)
    received: list[tuple[str, float]] = []

    full_text = speaker.speak_stream(
        ["Hola. ", "¿Cómo estás?"],
        on_sentence=lambda text, ms: received.append((text, ms)),
    )

    assert full_text == "Hola. ¿Cómo estás?"
    assert tts.spoken_texts == ["Hola.", "¿Cómo estás?"]
    assert output.played_chunks == 2
    assert received == [("Hola.", 45.0), ("¿Cómo estás?", 45.0)]
