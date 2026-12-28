# Changelog

Todos los cambios relevantes de **Kaelix** se documentan en este archivo siguiendo [Keep a Changelog](https://keepachangelog.com/es-ES/1.1.0/) y [Versionado Semántico](https://semver.org/lang/es/).

## [Unreleased]

## [0.2.0] - 2026-12-28

### Added
- Pipeline de integración continua en GitHub Actions (`.github/workflows/ci.yml`) para validar `ruff` y `pytest` automáticamente en cada Push y Pull Request.
- Documentación técnica completa en `README.md` (arquitectura, requisitos, guía de arranque y roadmap).
- Decisión de arquitectura para transporte y protocolo IPC (`docs/adr/0001-ipc-transport-and-protocol.md`) y contrato JSON Schema (`contracts/ipc_v1.schema.json`).
- Modelos Pydantic NDJSON (`CommandRequest`, `CommandResponse`) y puerto IPC (`BodyClientPort`) en `brain/src/kaelix_brain/ipc/` con pruebas de sincronización de contrato.
- Demonio de ejecución segura en Rust (`body/`) con arquitectura hexagonal, servidor IPC NDJSON sobre Unix Domain Socket (`0600`), lista blanca de acciones (`ping`, `system_info`, `media_control`, `open_app`) y pruebas de integración.
- Job de CI para Rust (`cargo fmt`, `cargo clippy` y `cargo test`) en `.github/workflows/ci.yml`.
- Cliente IPC sobre Unix Domain Socket (`UnixSocketBodyClient`), enrutador de acciones en streaming (`ActionRouter`) e integración de *tool calling* en `kaelix_brain` con pruebas unitarias y de socket real.

## [0.1.0] - 2026-12-26

### Added
- Captura de audio a 16 kHz (`SoundDeviceInput`), detección de voz en CPU (`SileroVadAdapter`) y segmentador de frases (`SpeechSegmenter`) con pruebas unitarias.
- Puerto de reconocimiento de voz (`SttPort`), adaptador local en CPU con `faster-whisper` (`small` + `int8`) y orquestador de escucha (`VoiceListener`) con pruebas unitarias.
- Puerto LLM en streaming (`LlmPort`), adaptador compatible con `llama-server` (`OpenAICompatibleLlmAdapter`) y gestor conversacional con historial corto (`VoiceAssistant`) con pruebas unitarias.
- Puerto de síntesis y reproducción de voz (`TtsPort`, `AudioOutputPort`), adaptador local en CPU con `piper-tts` (`PiperTtsAdapter`), divisor de frases en streaming (`iter_sentences`), orquestador (`VoiceSpeaker`) y punto de entrada ejecutable (`python -m kaelix_brain`).

[Unreleased]: https://github.com/LordAguaKate/kaelix/compare/v0.2.0...HEAD
[0.2.0]: https://github.com/LordAguaKate/kaelix/compare/v0.1.0...v0.2.0
[0.1.0]: https://github.com/LordAguaKate/kaelix/releases/tag/v0.1.0