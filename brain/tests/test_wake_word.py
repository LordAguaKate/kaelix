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

def test_sleep_phrase_closes_active_window_immediately() -> None:
    clock = FakeClock()
    gate = WakeWordGate(clock=clock)

    gate.evaluate("Oye Kaelix")
    active_before_sleep = gate.is_active
    assert active_before_sleep is True

    sleep_decision = gate.evaluate("Descansa, Kaelix.")
    assert sleep_decision.should_respond is True
    assert sleep_decision.entered_sleep is True
    assert sleep_decision.needs_ack_only is False
    assert sleep_decision.text == ""
    assert gate.is_active is False

    clock.advance(1.0)
    after = gate.evaluate("¿Sigues escuchando?")
    assert after.should_respond is False


def test_sleep_phrase_is_ignored_when_already_idle() -> None:
    gate = WakeWordGate(clock=FakeClock())

    decision = gate.evaluate("Hasta luego.")

    assert decision.should_respond is False
    assert decision.entered_sleep is False
    assert gate.is_active is False


def test_wake_word_followed_by_sleep_phrase_enters_sleep() -> None:
    gate = WakeWordGate(clock=FakeClock())

    decision = gate.evaluate("Oye Kaelix, modo espera.")

    assert decision.should_respond is True
    assert decision.triggered_by_wake_word is True
    assert decision.entered_sleep is True
    assert gate.is_active is False


def test_sleep_phrase_does_not_trigger_inside_longer_question() -> None:
    gate = WakeWordGate(clock=FakeClock())
    gate.evaluate("Kaelix")

    decision = gate.evaluate("¿Qué es el modo espera en Linux?")

    assert decision.should_respond is True
    assert decision.entered_sleep is False
    assert decision.text == "¿Qué es el modo espera en Linux?"

def test_sleep_phrase_tolerates_stt_connector_and_courtesy_words() -> None:
    gate = WakeWordGate(clock=FakeClock())
    gate.evaluate("Oye Kaelix")

    decision = gate.evaluate("¡Descansa a Kaelix!")

    assert decision.should_respond is True
    assert decision.entered_sleep is True
    active_after_connector = gate.is_active
    assert active_after_connector is False

    gate.evaluate("Kaelix")
    polite = gate.evaluate("Modo espera, por favor.")
    assert polite.entered_sleep is True
    assert gate.is_active is False
