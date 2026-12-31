from kaelix_brain.domain.wake_word import WakeWordConfig
from kaelix_brain.pipeline.wake_word import WakeWordGate


class FakeClock:
    def __init__(self, now: float = 100.0) -> None:
        self.now = now

    def __call__(self) -> float:
        return self.now

    def advance(self, seconds: float) -> None:
        self.now += seconds


def test_ignores_speech_without_wake_word_when_idle() -> None:
    gate = WakeWordGate(clock=FakeClock())

    decision = gate.evaluate("Ayer instalé Kaelix en Linux y funcionó bien.")

    assert decision.should_respond is False
    assert decision.text == ""
    assert gate.is_active is False


def test_triggers_on_wake_phrase_with_command_and_strips_prefix() -> None:
    gate = WakeWordGate(clock=FakeClock())

    decision = gate.evaluate("Oye Kaelix, sube el volumen un 10 por ciento.")

    assert decision.should_respond is True
    assert decision.triggered_by_wake_word is True
    assert decision.needs_ack_only is False
    assert decision.text == "sube el volumen un 10 por ciento."
    assert gate.is_active is True


def test_triggers_ack_only_when_only_wake_phrase_is_spoken() -> None:
    gate = WakeWordGate(clock=FakeClock())

    decision = gate.evaluate("¡Hey, Kaelix!")

    assert decision.should_respond is True
    assert decision.triggered_by_wake_word is True
    assert decision.needs_ack_only is True
    assert decision.text == ""
    assert gate.is_active is True


def test_keeps_conversation_active_within_window_and_expires() -> None:
    clock = FakeClock()
    gate = WakeWordGate(
        config=WakeWordConfig(active_window_sec=10.0),
        clock=clock,
    )

    gate.evaluate("Kaelix, abre la terminal")
    clock.advance(6.0)
    follow_up = gate.evaluate("¿Y qué día es hoy?")
    assert follow_up.should_respond is True
    assert follow_up.triggered_by_wake_word is False
    assert follow_up.text == "¿Y qué día es hoy?"

    # touch() reinicia el contador al terminar de responder
    clock.advance(8.0)
    gate.touch()
    clock.advance(9.0)
    assert gate.is_active is True

    clock.advance(2.0)
    expired = gate.evaluate("Esto ya no debería pasar")
    assert expired.should_respond is False


def test_matches_case_accents_and_punctuation_tolerantly() -> None:
    gate = WakeWordGate(clock=FakeClock())

    decision = gate.evaluate("¡Óye, Káelix! ¿Cómo estás?")

    assert decision.should_respond is True
    assert decision.text == "¿Cómo estás?"


def test_disabled_gate_passes_everything_through() -> None:
    gate = WakeWordGate(
        config=WakeWordConfig(enabled=False),
        clock=FakeClock(),
    )

    decision = gate.evaluate("Hola sin palabra clave")

    assert decision.should_respond is True
    assert decision.triggered_by_wake_word is False
    assert decision.text == "Hola sin palabra clave"
