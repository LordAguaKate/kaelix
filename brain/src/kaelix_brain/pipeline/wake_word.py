import re
import time
import unicodedata
from collections.abc import Callable

from kaelix_brain.domain.wake_word import WakeDecision, WakeWordConfig

_WORD_RE = re.compile(r"\w+", re.UNICODE)
_LEADING_SEP = " \t\n\r,.;:!?-\"'"


def _normalize_word(word: str) -> str:
    decomposed = unicodedata.normalize("NFD", word)
    without_accents = "".join(ch for ch in decomposed if unicodedata.category(ch) != "Mn")
    return without_accents.casefold()


def _tokenize(text: str) -> tuple[str, ...]:
    return tuple(_normalize_word(match.group(0)) for match in _WORD_RE.finditer(text))


class WakeWordGate:
    """Compuerta de activación por palabra clave con ventana de conversación continua."""

    def __init__(
        self,
        config: WakeWordConfig | None = None,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self._config = config or WakeWordConfig()
        self._clock = clock
        self._active_until: float | None = None

        parsed_phrases = [
            tokens for phrase in self._config.phrases 
            if (tokens := _tokenize(phrase))
            ]
        # Ordenar por longitud descendente para priorizar "oye kaelix" antes que "kaelix".
        self._phrases: tuple[tuple[str, ...], ...] = tuple(
            sorted(set(parsed_phrases), key=len, reverse=True)
        )

    @property
    def enabled(self) -> bool:
        return self._config.enabled

    @property
    def ack_message(self) -> str:
        return self._config.ack_message

    @property
    def is_active(self) -> bool:
        if not self._config.enabled:
            return True
        return self._active_until is not None and self._clock() <= self._active_until

    def touch(self) -> None:
        """Extiende la ventana activa (llamar al terminar de hablar Kaelix)."""
        if self._config.enabled:
            self._open_window(self._clock())

    def reset(self) -> None:
        """Cierra la ventana activa y vuelve al modo espera."""
        self._active_until = None

    def evaluate(self, text: str) -> WakeDecision:
        cleaned = text.strip()
        if not cleaned:
            return WakeDecision(
                should_respond=False,
                text="",
                triggered_by_wake_word=False,
                needs_ack_only=False,
            )

        if not self._config.enabled:
            return WakeDecision(
                should_respond=True,
                text=cleaned,
                triggered_by_wake_word=False,
                needs_ack_only=False,
            )

        now = self._clock()
        matched, remainder = self._extract_after_wake_word(cleaned)
        if matched:
            self._open_window(now)
            return WakeDecision(
                should_respond=True,
                text=remainder,
                triggered_by_wake_word=True,
                needs_ack_only=not remainder,
            )

        if self._active_until is not None and now <= self._active_until:
            self._open_window(now)
            return WakeDecision(
                should_respond=True,
                text=cleaned,
                triggered_by_wake_word=False,
                needs_ack_only=False,
            )

        return WakeDecision(
            should_respond=False,
            text="",
            triggered_by_wake_word=False,
            needs_ack_only=False,
        )

    def _open_window(self, now: float) -> None:
        if self._config.active_window_sec > 0.0:
            self._active_until = now + self._config.active_window_sec
        else:
            self._active_until = None

    def _extract_after_wake_word(self, text: str) -> tuple[bool, str]:
        matches = list(_WORD_RE.finditer(text))
        if not matches:
            return False, ""

        utterance_tokens = tuple(_normalize_word(m.group(0)) for m in matches)
        for phrase_tokens in self._phrases:
            length = len(phrase_tokens)
            if len(utterance_tokens) >= length and utterance_tokens[:length] == phrase_tokens:
                end_pos = matches[length - 1].end()
                remainder = text[end_pos:].lstrip(_LEADING_SEP).strip()
                return True, remainder

        return False, ""
