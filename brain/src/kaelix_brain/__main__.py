from collections.abc import Iterator
from pathlib import Path

import httpx

from kaelix_brain.adapters.faster_whisper_stt import FasterWhisperAdapter
from kaelix_brain.adapters.openai_compat_llm import OpenAICompatibleLlmAdapter
from kaelix_brain.adapters.silero_vad import SileroVadAdapter
from kaelix_brain.adapters.sounddevice_input import SoundDeviceInput
from kaelix_brain.adapters.sounddevice_output import SoundDeviceOutput
from kaelix_brain.adapters.tts_factory import build_tts_adapter
from kaelix_brain.config import load_config
from kaelix_brain.domain.llm import DEFAULT_SYSTEM_PROMPT
from kaelix_brain.ipc.protocol import CommandRequest, CommandResponse
from kaelix_brain.ipc.unix_client import UnixSocketBodyClient
from kaelix_brain.pipeline.action_router import TOOLS_SYSTEM_PROMPT, ActionRouter
from kaelix_brain.pipeline.assistant import VoiceAssistant
from kaelix_brain.pipeline.listener import VoiceListener
from kaelix_brain.pipeline.segmenter import SpeechSegmenter
from kaelix_brain.pipeline.speaker import VoiceSpeaker
from kaelix_brain.pipeline.wake_word import WakeWordGate


def _log_action(req: CommandRequest, res: CommandResponse) -> None:
    detail = f" — {res.message}" if res.status != "ok" else ""
    print(f"[IPC {res.latency_ms:.2f} ms | {res.status} | {req.action}{detail}] ", end="")


def _log_parse_error(raw_json: str) -> None:
    print(f"[IPC parse_error] {raw_json!r} ", end="")


def main() -> None:
    project_root = Path(__file__).resolve().parents[3]
    models_dir = project_root / "models"
    config, config_path = load_config(project_root=project_root)

    print("Cargando Kaelix (VAD + STT + LLM + TTS + IPC)...")
    if config_path is not None:
        print(f"[Config] Cargada desde {config_path}")
    else:
        print("[Config] Usando valores por defecto (sin config.toml).")

    llm_config = config.llm
    if llm_config.system_prompt == DEFAULT_SYSTEM_PROMPT:
        llm_config = llm_config.model_copy(update={"system_prompt": TOOLS_SYSTEM_PROMPT})

    mic = SoundDeviceInput()
    speaker_out = SoundDeviceOutput(
        device=config.audio.output_device,
        pre_roll_ms=config.audio.pre_roll_ms,
        post_roll_ms=config.audio.post_roll_ms,
    )
    vad = SileroVadAdapter(models_dir / "vad" / "silero_vad.onnx")
    stt = FasterWhisperAdapter(models_dir / "stt", config=config.stt)
    llm = OpenAICompatibleLlmAdapter(config=llm_config)
    tts, tts_label = build_tts_adapter(
        models_dir,
        engine=config.tts.engine,
        kokoro_config=config.tts.kokoro,
        piper_config=config.tts.piper,
        allow_fallback=config.tts.engine == "kokoro",
    )
    print(f"[TTS] Motor activo: {tts_label}")

    socket_path = Path(config.ipc.socket_path) if config.ipc.socket_path else None
    body_client = UnixSocketBodyClient(
        socket_path=socket_path,
        timeout=config.ipc.timeout_s,
    )

    try:
        ping = body_client.send(CommandRequest(action="ping"))
        print(
            f"[IPC] Conectado a kaelix-body ({ping.latency_ms:.2f} ms) "
            f"en {body_client.socket_path}"
        )
    except OSError:
        print(
            f"[IPC] kaelix-body no detectado en {body_client.socket_path} "
            "(las acciones del sistema quedarán en espera)."
        )

    listener = VoiceListener(SpeechSegmenter(mic, vad), stt)
    assistant = VoiceAssistant(llm, config=llm_config)
    router = ActionRouter(body_client)
    speaker = VoiceSpeaker(tts, speaker_out)
    wake_gate = WakeWordGate(config=config.wake_word)

    if wake_gate.enabled:
        print(
            f"[WakeWord] Activo (ventana continua: {config.wake_word.active_window_sec:.0f} s). "
            "Di 'Oye Kaelix' para iniciar (Ctrl+C para salir)..."
        )
    else:
        print("Kaelix listo (modo escucha continua). Háblale en español (Ctrl+C para salir)...")

    try:
        for res in listener.listen():
            decision = wake_gate.evaluate(res.text)
            if not decision.should_respond:
                print(f"\n[En espera | {res.latency_ms:.0f} ms STT] Ignorado: {res.text}")
                continue

            print(f"\nTú [{res.latency_ms:.0f} ms STT]: {res.text}")
            mic.set_muted(True)
            try:
                print("Kaelix: ", end="", flush=True)
                stream: Iterator[str]
                if decision.entered_sleep:
                    stream = iter([wake_gate.sleep_ack_message])
                elif decision.needs_ack_only:
                    stream = iter([wake_gate.ack_message])
                else:
                    stream = router.process_stream(
                        assistant.ask_stream(decision.text),
                        on_action=_log_action,
                        on_parse_error=_log_parse_error,
                    )
                speaker.speak_stream(
                    stream,
                    on_sentence=lambda sentence, ms: print(
                        f"{sentence} [{ms:.0f} ms TTS] ",
                        end="",
                        flush=True,
                    ),
                )
                print()
                if not decision.entered_sleep:
                    wake_gate.touch()

            except httpx.ConnectError:
                print(
                    f"\n[Error] No se pudo conectar con llama-server "
                    f"en {llm_config.base_url}."
                )
            finally:
                vad.reset()
                mic.set_muted(False)
    except KeyboardInterrupt:
        speaker.stop()
        mic.close()
        llm.close()
        body_client.close()
        print("\nKaelix detenido.")


if __name__ == "__main__":
    main()
