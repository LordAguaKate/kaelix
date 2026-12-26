from collections.abc import Callable, Iterable

from kaelix_brain.domain.tts import AudioOutputPort, TtsPort
from kaelix_brain.pipeline.sentence_splitter import iter_sentences


class VoiceSpeaker:
    """Sintetiza y reproduce respuestas en streaming frase por frase."""

    def __init__(self, tts: TtsPort, output: AudioOutputPort) -> None:
        self._tts = tts
        self._output = output

    def speak_stream(
        self,
        tokens: Iterable[str],
        on_sentence: Callable[[str, float], None] | None = None,
    ) -> str:
        spoken: list[str] = []
        for sentence in iter_sentences(tokens):
            audio = self._tts.synthesize(sentence)
            if on_sentence is not None:
                on_sentence(sentence, audio.latency_ms)
            self._output.play(audio)
            spoken.append(sentence)
        return " ".join(spoken)

    def stop(self) -> None:
        self._output.stop()
