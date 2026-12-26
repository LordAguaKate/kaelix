# Kaelix

[![CI](https://github.com/LordAguaKate/kaelix/actions/workflows/ci.yml/badge.svg)](https://github.com/LordAguaKate/kaelix/actions/workflows/ci.yml)
[![License: AGPL v3](https://img.shields.io/badge/License-AGPL_v3-blue.svg)](LICENSE)

Asistente de voz local y de baja latencia para Linux y Windows, diseñado como un monorepo con **arquitectura hexagonal y orientada a eventos** que combina un cerebro de IA en *streaming* (`Python`) con un demonio de ejecución del sistema (`Rust`).

## Estado actual (`v0.1.0`)

Pipeline de voz local funcionando de extremo a extremo sin depender de la nube:

```text
Micrófono (16 kHz) ──▶ Silero VAD (CPU) ──▶ Faster-Whisper small int8 (CPU)
                                                    │
Altavoces ◀── Piper TTS por frase (CPU) ◀── llama-server Vulkan (GPU)
```

## Estructura del monorepo

* `brain/` — Cerebro de IA en Python 3.12 (`uv`), dividido en `domain/` (puertos), `adapters/` (implementaciones) y `pipeline/` (orquestación).
* `body/` — Demonio de ejecución de acciones seguras del sistema operativo en Rust *(Fase 2)*.
* `contracts/` — Contratos IPC entre `brain` y `body` *(Fase 2)*.
* `models/` — Manifiesto de pesos (`manifest.json`) con verificación `SHA-256` (los binarios locales están ignorados en Git).
* `scripts/` — Utilidades de descarga y verificación de modelos (`download_models.py`).
* `docs/adr/` — Registros de decisiones de arquitectura (ADRs).

## Requisitos previos

* **Python 3.12** y **[`uv`](https://docs.astral.sh/uv/)**
* **`llama.cpp`** (`llama-server`) con aceleración GPU (recomendado backend **Vulkan** para GPUs con 4 GB de VRAM)
* **PortAudio / PipeWire** (en Linux) o **WASAPI** (en Windows) para captura y reproducción de audio

## Instalación y uso rápido

1. **Instalar dependencias del cerebro Python:**
   ```bash
   cd brain
   uv sync
   ```

2. **Descargar y verificar los modelos locales (`VAD`, `LLM`, `TTS`):**
   ```bash
   uv run python ../scripts/download_models.py
   ```
   *(El modelo de STT `faster-whisper` se descarga automáticamente en `models/stt/` en el primer arranque).*

3. **Levantar `llama-server` en una terminal (desde la raíz del repositorio):**
   ```bash
   llama-server \
     -m models/llm/qwen2.5-3b-instruct-q4_k_m.gguf \
     --host 127.0.0.1 \
     --port 8080 \
     -ngl 99 \
     -c 4096
   ```

4. **Ejecutar Kaelix en una segunda terminal:**
   ```bash
   cd brain
   uv run python -m kaelix_brain
   ```

## Pruebas y calidad de código

```bash
cd brain
uv run ruff check src/ tests/ ../scripts/download_models.py
uv run pytest -v
```

## Roadmap

* **`v0.1.0` (Completado):** Pipeline local de voz en streaming (VAD + STT + LLM + TTS).
* **`v0.2.0` (En curso):** Contratos IPC, demonio de ejecución segura en Rust (`body/`) y *tool calling* desde el LLM.
* **`v0.3.0`:** Activación por *wake word* (`"Hey Kaelix"`), archivo de configuración (`config.toml`) y mejora de voz TTS.
* **`v1.0.0`:** Primera versión estable multiplataforma (Linux y Windows).

## Licencia

Distribuido bajo la licencia **GNU AGPLv3**. Consulta el archivo [`LICENSE`](LICENSE) para más detalles.
