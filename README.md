# Kaelix

[![CI](https://github.com/LordAguaKate/kaelix/actions/workflows/ci.yml/badge.svg)](https://github.com/LordAguaKate/kaelix/actions/workflows/ci.yml)
[![License: AGPL v3](https://img.shields.io/badge/License-AGPL_v3-blue.svg)](LICENSE)

Asistente de voz **100 % local, privado y de baja latencia**, diseñado como un monorepo con **arquitectura hexagonal y orientada a eventos** que separa el cerebro de IA en *streaming* (`Python`) del demonio de ejecución segura del sistema operativo (`Rust`).

## Estado actual (`v0.3.0`)

Pipeline local completo con palabra de activación, ventana de conversación continua, síntesis neuronal y ejecución de acciones bajo lista blanca estricta:

```text
Micrófono (16 kHz) ──▶ Silero VAD (CPU) ──▶ Faster-Whisper small int8 (CPU)
                                                    │
                                                    ▼
                                         WakeWordGate ("Oye Kaelix")
                                         + ventana continua / modo espera
                                                    │
                                                    ▼
                                         llama-server Vulkan (GPU)
                                                    │
                                                    ▼
     Altavoces ◀── Kokoro-ONNX 24 kHz ◀── ActionRouter ⇄ IPC NDJSON (Unix Socket 0600) ⇄ kaelix-body (Rust)
                   (voz ef_dora / fallback Piper)
```

## Acciones del sistema soportadas

Todas las solicitudes pasan por un contrato compartido (`contracts/ipc_v1.schema.json`) y una **lista blanca estricta** en `kaelix-body` (sin ejecución arbitraria de shell):

| Acción | Parámetros principales | Ejemplo de uso por voz |
| :--- | :--- | :--- |
| `get_datetime` | `field`: `time`, `date`, `all` | *"¿Qué hora es?"*, *"¿Qué día es hoy?"* |
| `system_status` | `metric`: `battery`, `memory`, `cpu`, `all` | *"¿Cómo va la memoria RAM?"*, *"¿Cuánta batería tengo?"* |
| `system_info` | — | *"Dame información del sistema"* |
| `media_control` | `play_pause`, `next`, `previous`, `mute`, `get_volume`, `volume_up`/`volume_down` (`step` 1–50), `set_volume` (`level` 0–100) | *"Sube el volumen un 10 por ciento"*, *"¿En qué porcentaje está el volumen?"* |
| `open_app` | `app`: `terminal`, `browser`, `files`, `editor` (binarios configurables en `[body.apps]`) | *"Abre la terminal"*, *"Abre el editor"* |
| `open_url` | `url` (solo `https://` validado) o `query` (búsqueda web) | *"Abre YouTube"*, *"Busca noticias de tecnología"* |
| `ping` | *Healthcheck* interno de IPC | Verificación automática de conexión al arranque |

## Estructura del monorepo

* `brain/` — Cerebro de IA en Python 3.12 (`uv`), dividido en `domain/` (puertos), `adapters/` (VAD, STT, LLM, TTS Kokoro/Piper), `ipc/` (cliente NDJSON) y `pipeline/` (`WakeWordGate`, `ActionRouter`, `VoiceAssistant`, `VoiceSpeaker`).
* `body/` — Demonio de ejecución segura en Rust (`kaelix-body`) con servidor IPC sobre Unix Domain Socket (`0600`) y configuración compartida.
* `contracts/` — Contrato JSON Schema compartido (`ipc_v1.schema.json`) verificado automáticamente por pruebas en Rust y Python.
* `models/` — Manifiesto de modelos (`manifest.json`) con verificación `SHA-256` (los pesos locales están ignorados en Git).
* `scripts/` — Descarga verificada de modelos (`download_models.py`) y lanzador unificado (`run_kaelix.py`).
* `docs/adr/` — Registros de decisiones de arquitectura (`0001-ipc-transport-and-protocol.md`).
* `config.example.toml` — Plantilla documentada para personalizar `brain/` y `body/` desde un único `config.toml`.

## Requisitos previos

* **Python 3.12** y **[`uv`](https://docs.astral.sh/uv/)**
* **Rust y Cargo** (edición 2024)
* **`llama.cpp`** (`llama-server`) con aceleración GPU (recomendado backend **Vulkan** para GPUs con 4 GB de VRAM)
* **PortAudio / PipeWire** en Linux (o **WASAPI** en Windows)
* **Utilidades de escritorio en Linux** (opcionales según las acciones que uses): `wpctl` (WirePlumber/PipeWire), `playerctl` y `xdg-open`

## Instalación y arranque rápido

1. **Instalar dependencias del cerebro Python:**
   ```bash
   cd brain
   uv sync
   ```

2. **Descargar y verificar los modelos locales (`VAD`, `LLM`, `TTS` Kokoro y Piper):**
   ```bash
   uv run python ../scripts/download_models.py
   ```
   *(El modelo STT de `faster-whisper` se descarga automáticamente en `models/stt/` en el primer arranque).*

3. **Crear tu configuración local (opcional):**
   ```bash
   cd ..
   cp config.example.toml config.toml
   ```

4. **Iniciar Kaelix en un solo comando (desde la raíz del repositorio):**
   ```bash
   python3 scripts/run_kaelix.py
   ```
   El lanzador inicia `llama-server`, compila/arranca `kaelix-body`, valida la conexión HTTP e IPC y abre `kaelix-brain`. Al pulsar `Ctrl+C` detiene los tres procesos limpiamente.

   *Opciones útiles del lanzador:* `--release` (compila `kaelix-body` optimizado), `--no-llm` (si ya tienes `llama-server` corriendo aparte), `--verbose-llm` (muestra logs del LLM) y `--config /ruta/config.toml`.

<details>
<summary>Arranque manual en 3 terminales (alternativa)</summary>

1. **LLM local (raíz del repo):**
   ```bash
   llama-server -m models/llm/qwen2.5-3b-instruct-q4_k_m.gguf --host 127.0.0.1 --port 8080 -ngl 99 -c 4096
   ```
2. **Demonio Rust (`body/`):**
   ```bash
   cd body
   cargo run
   ```
3. **Cerebro de IA (`brain/`):**
   ```bash
   cd brain
   uv run python -m kaelix_brain
   ```
</details>

## Configuración (`config.toml`)

Tanto `kaelix-brain` como `kaelix-body` leen el mismo archivo `config.toml` en la raíz del proyecto (ignorado por Git). Puedes ajustar:

* **`[audio]`**: dispositivo de salida y rellenos *pre-roll* / *post-roll* para evitar cortes de audio.
* **`[stt]`**: tamaño del modelo Whisper, hilos CPU e `initial_prompt`.
* **`[llm]`**: `base_url`, temperatura, límite de tokens y *timeout*.
* **`[tts]`**: motor activo (`kokoro` o `piper`), voz (`ef_dora`, `em_alex`, `em_santa`) y velocidad.
* **`[wake_word]`**: activar/desactivar palabra clave, ventana continua (`15 s`), frases de activación y frases de reposo (`"descansa"`, `"modo espera"`, `"hasta luego"`).
* **`[ipc]` y `[body.apps]`**: ruta del socket IPC y ejecutables personalizados para `terminal`, `browser`, `files` y `editor`.

Las variables de entorno (`KAELIX_CONFIG`, `KAELIX_TTS_ENGINE`, `KAELIX_TTS_VOICE`, `KAELIX_LLM_BASE_URL`, `KAELIX_IPC_SOCKET`, `KAELIX_WAKE_WORD_ENABLED`) tienen prioridad sobre `config.toml`.

## Pruebas y calidad de código

```bash
# Rust (body/)
cd body
cargo fmt --check
cargo clippy --all-targets -- -D warnings
cargo test

# Python (brain/ y scripts/)
cd ../brain
uv run ruff check src/ tests/ ../scripts/
uv run pytest -v
```

## Roadmap

* **`v0.1.0` (Completado):** Pipeline local de voz en streaming (VAD + STT + LLM + TTS).
* **`v0.2.0` (Completado):** Contratos IPC, demonio de ejecución segura en Rust (`body/`) y *tool calling* desde el LLM.
* **`v0.3.0` (Completado):** Voz neuronal Kokoro-ONNX (`ef_dora`), `config.toml` compartido, `WakeWordGate` con modo reposo, catálogo inicial de acciones seguras y lanzador unificado.
* **`v0.4.0` (Próximo):** Síntesis TTS en paralelo (cola productor/consumidor sin pausas entre frases), historial conversacional limpio para herramientas, temporizadores y soporte nativo de acciones en Windows.
* **`v1.0.0`:** Primera versión estable multiplataforma (Linux y Windows).

## Licencia

Distribuido bajo la licencia **GNU AGPLv3**. Consulta el archivo [`LICENSE`](LICENSE) para más detalles.
