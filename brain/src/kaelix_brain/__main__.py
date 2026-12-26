from pathlib import Path

import httpx

from kaelix_brain.adapters.faster_whisper_stt import FasterWhisperAdapter
from kaelix_brain.adapters.openai_compat_llm import OpenAICompatibleLlmAdapter
from kaelix_brain.adapters.piper_tts import PiperTtsAdapter
from kaelix_brain.adapters.silero_vad import SileroVadAdapter
from kaelix_brain.adapters.sounddevice_input import SoundDeviceInput
from kaelix_brain.adapters.sounddevice_output import SoundDeviceOutput
from kaelix_brain.pipeline.assistant import VoiceAssistant
from kaelix_brain.pipeline.listener import VoiceListener
from kaelix_brain.pipeline.segmenter import SpeechSegmenter
from kaelix_brain.pipeline.speaker import VoiceSpeaker


def main() -> None:
    models_dir = Path(__file__).resolve().parents[3] / "models"
    print("Cargando Kaelix (VAD + STT + LLM + TTS)...")

    mic = SoundDeviceInput()
    speaker_out = SoundDeviceOutput()
    vad = SileroVadAdapter(models_dir / "vad" / "silero_vad.onnx")
    stt = FasterWhisperAdapter(models_dir / "stt")
    llm = OpenAICompatibleLlmAdapter()
    tts = PiperTtsAdapter(models_dir / "tts" / "es_MX-ald-medium.onnx")

    listener = VoiceListener(SpeechSegmenter(mic, vad), stt)
    assistant = VoiceAssistant(llm)
    speaker = VoiceSpeaker(tts, speaker_out)

    print("Kaelix listo. Háblale en español (Ctrl+C para salir)...")
    try:
        for res in listener.listen():
            print(f"\nTú [{res.latency_ms:.0f} ms STT]: {res.text}")
            mic.set_muted(True)
            try:
                print("Kaelix: ", end="", flush=True)
                speaker.speak_stream(
                    assistant.ask_stream(res.text),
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
        print("\nKaelix detenido.")


if __name__ == "__main__":
    main()
