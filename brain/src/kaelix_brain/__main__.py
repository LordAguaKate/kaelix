from pathlib import Path

import httpx

from kaelix_brain.adapters.faster_whisper_stt import FasterWhisperAdapter
from kaelix_brain.adapters.openai_compat_llm import OpenAICompatibleLlmAdapter
from kaelix_brain.adapters.silero_vad import SileroVadAdapter
from kaelix_brain.adapters.sounddevice_input import SoundDeviceInput
from kaelix_brain.adapters.sounddevice_output import SoundDeviceOutput
from kaelix_brain.adapters.tts_factory import build_tts_adapter
from kaelix_brain.domain.llm import LlmConfig
from kaelix_brain.ipc.protocol import CommandRequest, CommandResponse
from kaelix_brain.ipc.unix_client import UnixSocketBodyClient
from kaelix_brain.pipeline.action_router import TOOLS_SYSTEM_PROMPT, ActionRouter
from kaelix_brain.pipeline.assistant import VoiceAssistant
from kaelix_brain.pipeline.listener import VoiceListener
from kaelix_brain.pipeline.segmenter import SpeechSegmenter
from kaelix_brain.pipeline.speaker import VoiceSpeaker


def _log_action(req: CommandRequest, res: CommandResponse) -> None:
    detail = f" — {res.message}" if res.status != "ok" else ""
    print(f"[IPC {res.latency_ms:.2f} ms | {res.status} | {req.action}{detail}] ", end="")

def _log_parse_error(raw_json: str) -> None:
    print(f"[IPC parse_error] {raw_json!r} ", end="")


def main() -> None:
    models_dir = Path(__file__).resolve().parents[3] / "models"
    print("Cargando Kaelix (VAD + STT + LLM + TTS + IPC)...")

    mic = SoundDeviceInput()
    speaker_out = SoundDeviceOutput()
    vad = SileroVadAdapter(models_dir / "vad" / "silero_vad.onnx")
    stt = FasterWhisperAdapter(models_dir / "stt")
    llm = OpenAICompatibleLlmAdapter()
    tts, tts_label = build_tts_adapter(models_dir)
    print(f"[TTS] Motor activo: {tts_label}")
    body_client = UnixSocketBodyClient()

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
    assistant = VoiceAssistant(
    llm,
    config=LlmConfig(system_prompt=TOOLS_SYSTEM_PROMPT),
    )
    router = ActionRouter(body_client)
    speaker = VoiceSpeaker(tts, speaker_out)

    print("Kaelix listo. Háblale en español (Ctrl+C para salir)...")
    try:
        for res in listener.listen():
            print(f"\nTú [{res.latency_ms:.0f} ms STT]: {res.text}")
            mic.set_muted(True)
            try:
                print("Kaelix: ", end="", flush=True)
                stream = router.process_stream(
                    assistant.ask_stream(res.text),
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
            except httpx.ConnectError:
                print(
                    "\n[Error] No se pudo conectar con llama-server "
                    "en http://127.0.0.1:8080."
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
