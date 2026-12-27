# ADR-0001: Transporte IPC y protocolo de contratos entre Brain y Body

- **Estado:** Aceptado
- **Fecha:** 2026-12-26
- **Contexto:** Fase 2 (`v0.2.0`) — Comunicación entre `brain/` (Python) y `body/` (Rust)

## Contexto

`brain/` ejecuta inferencia de IA y gestiona la conversación en Python, mientras que `body/` será un demonio en Rust encargado de ejecutar acciones reales sobre el sistema operativo (Linux y Windows). Ambos procesos necesitan comunicarse con latencia sub-milisegundo, sin exponer puertos de red y con garantías estrictas de seguridad frente a alucinaciones del LLM.

## Decisión

1. **Transporte local sin red:**
   - **Linux:** Unix Domain Socket (`$XDG_RUNTIME_DIR/kaelix.sock`, con respaldo en `/tmp/kaelix.sock`).
   - **Windows:** Named Pipe (`\\.\pipe\kaelix`).
2. **Formato de mensajería:** **NDJSON** (JSON delimitado por salto de línea `\n`), codificado en UTF-8.
3. **Contrato versionado y fuente de verdad:** `contracts/ipc_v1.schema.json` (versión de protocolo `"1.0"`).
4. **Seguridad por lista blanca (whitelist):** `body/` nunca ejecuta cadenas arbitrarias de shell enviadas por el LLM. Solo acepta acciones tipadas y declaradas explícitamente (`ping`, `system_info`, `media_control`, `open_app`) con parámetros validados.

## Consecuencias

- **Positivas:** latencia mínima, cero puertos TCP abiertos, permisos nativos del sistema operativo, depuración trivial en texto plano y paridad entre Pydantic (`brain/`) y Serde (`body/`).
- **Compromisos:** cuando se introduzcan cambios incompatibles en el contrato se deberá incrementar `protocol_version` (p. ej. `"2.0"`) y actualizar tanto `brain/` como `body/`.
