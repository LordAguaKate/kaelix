import os
from pathlib import Path

from kaelix_brain.adapters.kokoro_tts import KokoroTtsAdapter
from kaelix_brain.adapters.piper_tts import PiperTtsAdapter
from kaelix_brain.domain.tts import KokoroTtsConfig, TtsConfig, TtsPort

KOKORO_MODEL_FILE = "kokoro-v1.0.onnx"
KOKORO_VOICES_FILE = "voices-v1.0.bin"
PIPER_MODEL_FILE = "es_MX-ald-medium.onnx"


def build_tts_adapter(
    models_dir: Path,
    engine: str | None = None,
    voice: str | None = None,
    kokoro_config: KokoroTtsConfig | None = None,
    piper_config: TtsConfig | None = None,
    allow_fallback: bool | None = None,
) -> tuple[TtsPort, str]:
    """Construye el adaptador TTS activo (Kokoro por defecto, con respaldo Piper)."""
    tts_dir = models_dir / "tts"
    env_engine = os.environ.get("KAELIX_TTS_ENGINE", "").strip().lower()
    selected_engine = (engine or env_engine or "kokoro").strip().lower()

    base_kokoro = kokoro_config or KokoroTtsConfig()
    env_voice = os.environ.get("KAELIX_TTS_VOICE", "").strip()
    selected_voice = voice or env_voice or base_kokoro.voice

    if selected_engine == "piper":
        return (
            PiperTtsAdapter(tts_dir / PIPER_MODEL_FILE, config=piper_config),
            "Piper (es_MX-ald-medium)",
        )

    if selected_engine != "kokoro":
        raise ValueError(
            f"Motor TTS no soportado: '{selected_engine}'. Usa 'kokoro' o 'piper'."
        )

    model_path = tts_dir / KOKORO_MODEL_FILE
    voices_path = tts_dir / KOKORO_VOICES_FILE
    if model_path.exists() and voices_path.exists():
        resolved_kokoro = base_kokoro.model_copy(update={"voice": selected_voice})
        adapter = KokoroTtsAdapter(
            model_path=model_path,
            voices_path=voices_path,
            config=resolved_kokoro,
        )
        return adapter, f"Kokoro ({resolved_kokoro.voice})"

    can_fallback = (
        allow_fallback
        if allow_fallback is not None
        else not (bool(engine) or env_engine == "kokoro")
    )
    piper_path = tts_dir / PIPER_MODEL_FILE
    if can_fallback and piper_path.exists():
        return (
            PiperTtsAdapter(piper_path, config=piper_config),
            "Piper (respaldo: faltan modelos de Kokoro)",
        )

    raise FileNotFoundError(
        f"Faltan archivos de Kokoro en {tts_dir}. "
        "Ejecuta 'uv run python ../scripts/download_models.py' para descargarlos."
    )
