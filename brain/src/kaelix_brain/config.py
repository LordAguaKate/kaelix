import copy
import os
import tomllib
from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from kaelix_brain.domain.llm import LlmConfig
from kaelix_brain.domain.stt import SttConfig
from kaelix_brain.domain.tts import KokoroTtsConfig, TtsConfig
from kaelix_brain.domain.wake_word import WakeWordConfig


class AudioOutputSettings(BaseModel):
    """Configuración de salida de audio en SoundDeviceOutput."""

    output_device: int | str | None = None
    pre_roll_ms: float = Field(default=120.0, ge=0.0, le=1000.0)
    post_roll_ms: float = Field(default=40.0, ge=0.0, le=1000.0)


class TtsSettings(BaseModel):
    """Selección y parámetros de los motores TTS soportados."""

    engine: Literal["kokoro", "piper"] = "kokoro"
    kokoro: KokoroTtsConfig = Field(default_factory=KokoroTtsConfig)
    piper: TtsConfig = Field(default_factory=TtsConfig)


class IpcSettings(BaseModel):
    """Parámetros de conexión IPC hacia kaelix-body."""

    socket_path: str | None = None
    timeout_s: float = Field(default=2.0, gt=0.0, le=30.0)


class KaelixConfig(BaseModel):
    """Configuración raíz de kaelix-brain (ignora secciones futuras como [body])."""

    model_config = ConfigDict(extra="ignore")

    audio: AudioOutputSettings = Field(default_factory=AudioOutputSettings)
    stt: SttConfig = Field(default_factory=SttConfig)
    llm: LlmConfig = Field(default_factory=LlmConfig)
    tts: TtsSettings = Field(default_factory=TtsSettings)
    ipc: IpcSettings = Field(default_factory=IpcSettings)
    wake_word: WakeWordConfig = Field(default_factory=WakeWordConfig)


def _apply_env_overrides(data: dict[str, Any]) -> dict[str, Any]:
    merged: dict[str, Any] = copy.deepcopy(data)

    env_engine = os.environ.get("KAELIX_TTS_ENGINE", "").strip().lower()
    if env_engine:
        tts_section = merged.setdefault("tts", {})
        if isinstance(tts_section, dict):
            tts_section["engine"] = env_engine

    env_voice = os.environ.get("KAELIX_TTS_VOICE", "").strip()
    if env_voice:
        tts_section = merged.setdefault("tts", {})
        if isinstance(tts_section, dict):
            kokoro_section = tts_section.setdefault("kokoro", {})
            if isinstance(kokoro_section, dict):
                kokoro_section["voice"] = env_voice

    env_llm_url = os.environ.get("KAELIX_LLM_BASE_URL", "").strip()
    if env_llm_url:
        llm_section = merged.setdefault("llm", {})
        if isinstance(llm_section, dict):
            llm_section["base_url"] = env_llm_url

    env_socket = os.environ.get("KAELIX_IPC_SOCKET", "").strip()
    if env_socket:
        ipc_section = merged.setdefault("ipc", {})
        if isinstance(ipc_section, dict):
            ipc_section["socket_path"] = env_socket

    env_wake = os.environ.get("KAELIX_WAKE_WORD_ENABLED", "").strip().lower()
    if env_wake in {"0", "false", "no", "off"}:
        wake_section = merged.setdefault("wake_word", {})
        if isinstance(wake_section, dict):
            wake_section["enabled"] = False
    elif env_wake in {"1", "true", "yes", "on"}:
        wake_section = merged.setdefault("wake_word", {})
        if isinstance(wake_section, dict):
            wake_section["enabled"] = True

    return merged


def load_config(
    path: Path | None = None,
    project_root: Path | None = None,
) -> tuple[KaelixConfig, Path | None]:
    """Carga config.toml si existe y aplica variables de entorno encima."""
    env_path = os.environ.get("KAELIX_CONFIG", "").strip()
    explicit = path is not None or bool(env_path)

    if path is not None:
        target = path
    elif env_path:
        target = Path(env_path)
    else:
        root = project_root or Path(__file__).resolve().parents[3]
        target = root / "config.toml"

    raw_data: dict[str, Any] = {}
    loaded_from: Path | None = None

    if target.exists():
        raw_data = tomllib.loads(target.read_text(encoding="utf-8"))
        loaded_from = target
    elif explicit:
        raise FileNotFoundError(f"Archivo de configuración no encontrado: {target}")

    merged = _apply_env_overrides(raw_data)
    return KaelixConfig.model_validate(merged), loaded_from
