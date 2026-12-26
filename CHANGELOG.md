# Changelog

Todos los cambios relevantes de **Kaelix** se documentan en este archivo siguiendo [Keep a Changelog](https://keepachangelog.com/es-ES/1.1.0/) y [Versionado Semántico](https://semver.org/lang/es/).

## [Unreleased]

### Added
- Estructura inicial de monorepo con Arquitectura Hexagonal + Eventos (`brain/` en Python y `body/` en Rust).
- Configuración de `.gitignore` híbrido y manifiesto base para modelos locales.
- Captura de audio a 16 kHz (`SoundDeviceInput`), detección de voz en CPU (`SileroVadAdapter`) y segmentador de frases (`SpeechSegmenter`) con pruebas unitarias.
- Puerto de reconocimiento de voz (`SttPort`), adaptador local en CPU con `faster-whisper` (`small` + `int8`) y orquestador de escucha (`VoiceListener`) con pruebas unitarias.
- Puerto LLM en streaming (`LlmPort`), adaptador compatible con `llama-server` (`OpenAICompatibleLlmAdapter`) y gestor conversacional con historial corto (`VoiceAssistant`) con pruebas unitarias.
- Puerto de síntesis y reproducción de voz (`TtsPort`, `AudioOutputPort`), adaptador local en CPU con `piper-tts` (`PiperTtsAdapter`), divisor de frases en streaming (`iter_sentences`), orquestador (`VoiceSpeaker`) y punto de entrada ejecutable (`python -m kaelix_brain`).
