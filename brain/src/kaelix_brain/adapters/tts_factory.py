import os
from pathlib import Path

from kaelix_brain.adapters.kokoro_tts import KokoroTtsAdapter
from kaelix_brain.adapters.piper_tts import PiperTtsAdapter
from kaelix_brain.domain.tts import KokoroTtsConfig, TtsPort

KOKORO_MODEL_FILE = "kokoro-v1.0.onnx"
KOKORO_VOICES_FILE = "voices-v1.0.bin"
PIPER_MODEL_FILE = "es_MX-ald-medium.onnx"


def build_tts_adapter(
    models_dir: Path,
    engine: str | None = None,
    voice: str | None = None,
) -> tuple[TtsPort, str]:
    """Construye el adaptador TTS activo (Kokoro por defecto, con respaldo Piper)."""
    tts_dir = models_dir / "tts"
    env_engine = os.environ.get("KAELIX_TTS_ENGINE", "").strip().lower()
    selected_engine = (engine or env_engine or "kokoro").strip().lower()
    selected_voice = voice or os.environ.get("KAELIX_TTS_VOICE", "").strip() or "ef_dora"

    if selected_engine == "piper":
        return PiperTtsAdapter(tts_dir / PIPER_MODEL_FILE), "Piper (es_MX-ald-medium)"

    if selected_engine != "kokoro":
        raise ValueError(
            f"Motor TTS no soportado: '{selected_engine}'. Usa 'kokoro' o 'piper'."
        )

    model_path = tts_dir / KOKORO_MODEL_FILE
    voices_path = tts_dir / KOKORO_VOICES_FILE
    if model_path.exists() and voices_path.exists():
        adapter = KokoroTtsAdapter(
            model_path=model_path,
            voices_path=voices_path,
            config=KokoroTtsConfig(voice=selected_voice),
        )
        return adapter, f"Kokoro ({selected_voice})"

    explicit_kokoro = bool(engine) or env_engine == "kokoro"
    piper_path = tts_dir / PIPER_MODEL_FILE
    if not explicit_kokoro and piper_path.exists():
        return (
            PiperTtsAdapter(piper_path),
            "Piper (respaldo: faltan modelos de Kokoro)",
        )

    raise FileNotFoundError(
        f"Faltan archivos de Kokoro en {tts_dir}. "
        "Ejecuta 'uv run python ../scripts/download_models.py' para descargarlos."
    )
