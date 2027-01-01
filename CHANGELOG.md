# Changelog

Todos los cambios relevantes de **Kaelix** se documentan en este archivo siguiendo [Keep a Changelog](https://keepachangelog.com/es-ES/1.1.0/) y [Versionado Semántico](https://semver.org/lang/es/).

## [Unreleased]

## [0.3.0] - 2027-01-01

### Added
- Soporte de paso configurable (`step` de `1` a `50`) en `volume_up`/`volume_down` y nuevo comando `set_volume` (`0` a `100`) con tope seguro (`-l 1.0`) en `kaelix-body`, `contracts/ipc_v1.schema.json` y el prompt de `ActionRouter`.
- Adaptador TTS neuronal `KokoroTtsAdapter` (24 kHz en CPU con voz por defecto `ef_dora`), fábrica `build_tts_adapter` con selección por variables de entorno (`KAELIX_TTS_ENGINE`, `KAELIX_TTS_VOICE`) y respaldo automático a Piper.
- Entradas de Kokoro v1.0 (`kokoro-v1.0.onnx` y `voices-v1.0.bin`) con validación `SHA-256` en `models/manifest.json` y pruebas unitarias sin dependencias de audio.
- Configuración externa en `config.toml` (con plantilla versionada `config.example.toml`, validación Pydantic vía `tomllib` y prioridad para variables de entorno `KAELIX_*`).
- Compuerta de palabra de activación `WakeWordGate` con tolerancia a tildes/puntuación, alias fonéticos configurables y ventana de conversación continua (`15 s` por defecto).
- Carga compartida de `config.toml` en `kaelix-body` (secciones `[ipc]` y `[body.apps]` en `config.example.toml`, prioridad para `KAELIX_CONFIG`/`KAELIX_IPC_SOCKET` y sobreescritura configurable de binarios en `OsSystemExecutor`).
- Nuevas acciones seguras en el contrato IPC v1, `kaelix-body` y `ActionRouter`: `get_datetime` (`time`/`date`/`all`), `system_status` (batería, RAM y CPU), `media_control` (`get_volume`) y `open_url` (validación estricta `https://` y búsqueda web).
- Palabras de reposo configurables (`sleep_phrases`) en `WakeWordGate` para cerrar la ventana activa de inmediato sin invocar al LLM.
- Lanzador unificado `scripts/run_kaelix.py` para iniciar y detener en un solo comando `llama-server`, `kaelix-body` y `kaelix-brain`, y actualización integral de `README.md` para `v0.3.0`.

### Fixed
- Traducción de respuestas `denied` y `error` de IPC a mensajes naturales en español para TTS en `ActionRouter`, conservando el diagnóstico técnico en consola.
- Extracción tolerante del primer objeto JSON (`raw_decode`) y registro de `parse_error` en consola en `ActionRouter` ante texto sobrante generado por el LLM.
- Relleno de silencio inicial (*pre-roll* de `120 ms`) y final (*post-roll* de `40 ms`) en `SoundDeviceOutput` para evitar recortes de audio al iniciar la reproducción en PipeWire/PortAudio.
- Retirada de `ping` del prompt conversacional de `ActionRouter` (conservándolo en IPC para *healthcheck*) para evitar respuestas accidentales `"pong"`.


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

[Unreleased]: https://github.com/LordAguaKate/kaelix/compare/v0.3.0...HEAD
[0.3.0]: https://github.com/LordAguaKate/kaelix/compare/v0.2.0...v0.3.0
[0.2.0]: https://github.com/LordAguaKate/kaelix/compare/v0.1.0...v0.2.0
[0.1.0]: https://github.com/LordAguaKate/kaelix/releases/tag/v0.1.0
