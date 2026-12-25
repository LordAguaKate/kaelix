from collections import deque
from collections.abc import Iterator

from kaelix_brain.domain.llm import ChatMessage, LlmConfig, LlmPort


class VoiceAssistant:
    """Gestiona el historial corto y transmite respuestas del LLM en streaming."""

    def __init__(
        self,
        llm: LlmPort,
        config: LlmConfig | None = None,
        max_history_turns: int = 6,
    ) -> None:
        self._llm = llm
        self._config = config or LlmConfig()
        self._history: deque[ChatMessage] = deque(maxlen=max_history_turns * 2)

    def ask_stream(self, user_text: str) -> Iterator[str]:
        cleaned = user_text.strip()
        if not cleaned:
            return

        messages = [
            ChatMessage(role="system", content=self._config.system_prompt),
            *self._history,
            ChatMessage(role="user", content=cleaned),
        ]

        reply_parts: list[str] = []
        for token in self._llm.stream_chat(messages):
            reply_parts.append(token)
            yield token

        full_reply = "".join(reply_parts).strip()
        if full_reply:
            self._history.append(ChatMessage(role="user", content=cleaned))
            self._history.append(ChatMessage(role="assistant", content=full_reply))

    def clear_history(self) -> None:
        self._history.clear()
