from pathlib import Path

import pytest
from pydantic import ValidationError

from kaelix_brain.config import load_config

ENV_KEYS = (
    "KAELIX_CONFIG",
    "KAELIX_TTS_ENGINE",
    "KAELIX_TTS_VOICE",
    "KAELIX_LLM_BASE_URL",
    "KAELIX_IPC_SOCKET",
    "KAELIX_WAKE_WORD_ENABLED",
)


def _clear_kaelix_env(monkeypatch: pytest.MonkeyPatch) -> None:
    for key in ENV_KEYS:
        monkeypatch.delenv(key, raising=False)


def test_load_config_returns_defaults_when_file_missing(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _clear_kaelix_env(monkeypatch)

    config, loaded_from = load_config(project_root=tmp_path)

    assert loaded_from is None
    assert config.tts.engine == "kokoro"
    assert config.tts.kokoro.voice == "ef_dora"
    assert config.audio.pre_roll_ms == 120.0
    assert config.wake_word.enabled is True
    assert config.wake_word.active_window_sec == 15.0


def test_load_config_parses_repo_example_toml(monkeypatch: pytest.MonkeyPatch) -> None:
    _clear_kaelix_env(monkeypatch)
    example_path = Path(__file__).resolve().parents[2] / "config.example.toml"

    config, loaded_from = load_config(path=example_path)

    assert loaded_from == example_path
    assert config.tts.engine == "kokoro"
    assert config.tts.kokoro.voice == "ef_dora"
    assert config.stt.language == "es"
    assert config.llm.base_url == "http://127.0.0.1:8080"
    assert "oye kaelix" in config.wake_word.phrases


def test_load_config_ignores_future_body_section(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _clear_kaelix_env(monkeypatch)
    cfg_file = tmp_path / "config.toml"
    cfg_file.write_text(
        '[wake_word]\nactive_window_sec = 25.0\n\n[body]\nterminal = "kitty"\n',
        encoding="utf-8",
    )

    config, loaded_from = load_config(project_root=tmp_path)

    assert loaded_from == cfg_file
    assert config.wake_word.active_window_sec == 25.0


def test_load_config_env_overrides_toml_values(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _clear_kaelix_env(monkeypatch)
    cfg_file = tmp_path / "config.toml"
    cfg_file.write_text(
        '[tts]\nengine = "kokoro"\n\n[wake_word]\nenabled = true\n',
        encoding="utf-8",
    )

    monkeypatch.setenv("KAELIX_TTS_ENGINE", "piper")
    monkeypatch.setenv("KAELIX_TTS_VOICE", "em_alex")
    monkeypatch.setenv("KAELIX_LLM_BASE_URL", "http://127.0.0.1:9090")
    monkeypatch.setenv("KAELIX_IPC_SOCKET", "/tmp/custom-kaelix.sock")
    monkeypatch.setenv("KAELIX_WAKE_WORD_ENABLED", "false")

    config, _ = load_config(project_root=tmp_path)

    assert config.tts.engine == "piper"
    assert config.tts.kokoro.voice == "em_alex"
    assert config.llm.base_url == "http://127.0.0.1:9090"
    assert config.ipc.socket_path == "/tmp/custom-kaelix.sock"
    assert config.wake_word.enabled is False


def test_load_config_raises_on_missing_explicit_path(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _clear_kaelix_env(monkeypatch)

    with pytest.raises(FileNotFoundError):
        load_config(path=tmp_path / "no_existe.toml")


def test_load_config_rejects_invalid_values(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _clear_kaelix_env(monkeypatch)
    cfg_file = tmp_path / "config.toml"
    cfg_file.write_text('[tts]\nengine = "invalido"\n', encoding="utf-8")

    with pytest.raises(ValidationError):
        load_config(project_root=tmp_path)
