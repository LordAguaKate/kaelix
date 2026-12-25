import json
from collections.abc import Iterator, Sequence

import httpx

from kaelix_brain.domain.llm import ChatMessage, LlmConfig


class OpenAICompatibleLlmAdapter:
    """Adaptador LLM en streaming contra un servidor local tipo llama-server."""

    def __init__(self, config: LlmConfig | None = None) -> None:
        self._config = config or LlmConfig()
        self._client = httpx.Client(
            base_url=self._config.base_url.rstrip("/"),
            timeout=httpx.Timeout(self._config.timeout_s, connect=5.0),
        )

    def stream_chat(self, messages: Sequence[ChatMessage]) -> Iterator[str]:
        payload = {
            "model": self._config.model,
            "messages": [{"role": m.role, "content": m.content} for m in messages],
            "temperature": self._config.temperature,
            "max_tokens": self._config.max_tokens,
            "stream": True,
        }
        with self._client.stream("POST", "/v1/chat/completions", json=payload) as response:
            response.raise_for_status()
            for raw_line in response.iter_lines():
                if not raw_line.startswith("data:"):
                    continue
                data_str = raw_line[5:].strip()
                if not data_str or data_str == "[DONE]":
                    break
                chunk = json.loads(data_str)
                choices = chunk.get("choices") or []
                if not choices:
                    continue
                delta = choices[0].get("delta") or {}
                content = delta.get("content")
                if isinstance(content, str) and content:
                    yield content

    def close(self) -> None:
        self._client.close()
