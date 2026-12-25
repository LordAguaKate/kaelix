from collections.abc import Iterator, Sequence

from kaelix_brain.domain.llm import ChatMessage, LlmConfig
from kaelix_brain.pipeline.assistant import VoiceAssistant


class FakeLlm:
    def __init__(self, chunks: list[str]) -> None:
        self._chunks = chunks
        self.received_messages: list[list[ChatMessage]] = []

    def stream_chat(self, messages: Sequence[ChatMessage]) -> Iterator[str]:
        self.received_messages.append(list(messages))
        yield from self._chunks

    def close(self) -> None:
        pass


def test_ask_stream_yields_tokens_and_stores_history() -> None:
    llm = FakeLlm(["Hola, ", "soy Kaelix."])
    assistant = VoiceAssistant(llm, LlmConfig(), max_history_turns=2)

    tokens = list(assistant.ask_stream("Hola"))
    assert tokens == ["Hola, ", "soy Kaelix."]

    list(assistant.ask_stream("¿Cómo estás?"))
    second_call = llm.received_messages[1]
    assert [m.role for m in second_call] == ["system", "user", "assistant", "user"]
    assert second_call[2].content == "Hola, soy Kaelix."


def test_ask_stream_ignores_blank_input() -> None:
    llm = FakeLlm(["No debería llamarse"])
    assistant = VoiceAssistant(llm)

    assert list(assistant.ask_stream("   ")) == []
    assert llm.received_messages == []
