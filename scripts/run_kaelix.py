"""Lanzador unificado para Kaelix (llama-server + kaelix-body + kaelix-brain)."""

import argparse
import json
import os
import shutil
import socket
import subprocess
import sys
import time
import tomllib
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any

DEFAULT_LLM_URL = "http://127.0.0.1:8080"
DEFAULT_LLM_MODEL = Path("models/llm/qwen2.5-3b-instruct-q4_k_m.gguf")


def _load_raw_toml(root: Path, explicit_path: Path | None) -> dict[str, Any]:
    env_cfg = os.environ.get("KAELIX_CONFIG", "").strip()
    target = explicit_path or (Path(env_cfg) if env_cfg else root / "config.toml")
    if not target.exists():
        if explicit_path is not None or env_cfg:
            raise FileNotFoundError(f"Archivo de configuración no encontrado: {target}")
        return {}
    return tomllib.loads(target.read_text(encoding="utf-8"))


def _resolve_llm_url(cfg: dict[str, Any]) -> str:
    env_url = os.environ.get("KAELIX_LLM_BASE_URL", "").strip()
    if env_url:
        return env_url.rstrip("/")
    llm_section = cfg.get("llm")
    if isinstance(llm_section, dict):
        raw = str(llm_section.get("base_url", "")).strip()
        if raw:
            return raw.rstrip("/")
    return DEFAULT_LLM_URL


def _resolve_socket_path(cfg: dict[str, Any]) -> Path:
    env_sock = os.environ.get("KAELIX_IPC_SOCKET", "").strip()
    if env_sock:
        return Path(env_sock)
    ipc_section = cfg.get("ipc")
    if isinstance(ipc_section, dict):
        raw = str(ipc_section.get("socket_path", "")).strip()
        if raw:
            return Path(raw)
    runtime_dir = os.environ.get("XDG_RUNTIME_DIR", "").strip()
    if runtime_dir:
        return Path(runtime_dir) / "kaelix.sock"
    return Path("/tmp/kaelix.sock")


def _is_llm_ready(base_url: str) -> bool:
    for endpoint in ("/health", "/v1/models"):
        try:
            with urllib.request.urlopen(f"{base_url}{endpoint}", timeout=1.5) as resp:
                if resp.status == 200:
                    return True
        except (urllib.error.URLError, TimeoutError, OSError):
            continue
    return False


def _wait_for_llm(
    base_url: str,
    proc: subprocess.Popen[bytes],
    timeout_s: float = 60.0,
) -> None:
    deadline = time.monotonic() + timeout_s
    while time.monotonic() < deadline:
        if proc.poll() is not None:
            raise RuntimeError(
                f"llama-server terminó inesperadamente (código {proc.returncode}). "
                "Ejecuta con --verbose-llm para ver el detalle."
            )
        if _is_llm_ready(base_url):
            return
        time.sleep(0.4)
    raise TimeoutError(f"llama-server no respondió en {base_url} tras {timeout_s:.0f} s.")


def _ping_ipc_socket(socket_path: Path) -> bool:
    if not hasattr(socket, "AF_UNIX") or not socket_path.exists():
        return False
    payload = (
        json.dumps(
            {
                "protocol_version": "1.0",
                "request_id": "launcher-ping",
                "action": "ping",
                "params": {},
            }
        )
        + "\n"
    ).encode("utf-8")
    try:
        with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as sock:
            sock.settimeout(1.0)
            sock.connect(str(socket_path))
            sock.sendall(payload)
            with sock.makefile("rb") as reader:
                line = reader.readline()
        data = json.loads(line.decode("utf-8"))
        return data.get("status") == "ok"
    except (OSError, ValueError):
        return False


def _wait_for_body(
    socket_path: Path,
    proc: subprocess.Popen[bytes],
    timeout_s: float = 15.0,
) -> None:
    deadline = time.monotonic() + timeout_s
    while time.monotonic() < deadline:
        if proc.poll() is not None:
            raise RuntimeError(
                f"kaelix-body terminó inesperadamente (código {proc.returncode})."
            )
        if _ping_ipc_socket(socket_path):
            return
        time.sleep(0.2)
    raise TimeoutError(f"kaelix-body no respondió en {socket_path} tras {timeout_s:.0f} s.")


def _stop_process(name: str, proc: subprocess.Popen[bytes] | None) -> None:
    if proc is None or proc.poll() is not None:
        return
    print(f"[Launcher] Deteniendo {name}...")
    proc.terminate()
    try:
        proc.wait(timeout=5.0)
    except subprocess.TimeoutExpired:
        proc.kill()
        proc.wait(timeout=2.0)


def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Inicia Kaelix completo (llama-server, kaelix-body y kaelix-brain).",
    )
    parser.add_argument(
        "--config",
        type=Path,
        default=None,
        help="Ruta a un archivo config.toml personalizado.",
    )
    parser.add_argument(
        "--model",
        type=Path,
        default=None,
        help=f"Ruta al modelo GGUF (por defecto: {DEFAULT_LLM_MODEL}).",
    )
    parser.add_argument(
        "--ngl",
        type=int,
        default=99,
        help="Capas cargadas en GPU para llama-server (por defecto: 99).",
    )
    parser.add_argument(
        "--ctx-size",
        type=int,
        default=4096,
        help="Ventana de contexto para llama-server (por defecto: 4096).",
    )
    parser.add_argument(
        "--release",
        action="store_true",
        help="Compila y ejecuta kaelix-body en perfil release.",
    )
    parser.add_argument(
        "--no-build",
        action="store_true",
        help="Omite 'cargo build' si el binario de kaelix-body ya existe.",
    )
    parser.add_argument(
        "--no-llm",
        action="store_true",
        help="No inicia llama-server (asume un servidor LLM externo).",
    )
    parser.add_argument(
        "--no-body",
        action="store_true",
        help="No inicia kaelix-body (modo solo conversación o demonio ya activo).",
    )
    parser.add_argument(
        "--verbose-llm",
        action="store_true",
        help="Muestra la salida completa de llama-server en consola.",
    )
    return parser.parse_args()


def main() -> int:
    args = _parse_args()
    root = Path(__file__).resolve().parents[1]
    env = os.environ.copy()
    if args.config is not None:
        env["KAELIX_CONFIG"] = str(args.config.resolve())

    cfg = _load_raw_toml(root, args.config)
    llm_url = _resolve_llm_url(cfg)
    socket_path = _resolve_socket_path(cfg)
    parsed_url = urllib.parse.urlparse(llm_url)
    llm_host = parsed_url.hostname or "127.0.0.1"
    llm_port = parsed_url.port or 8080

    llm_proc: subprocess.Popen[bytes] | None = None
    body_proc: subprocess.Popen[bytes] | None = None

    try:
        # 1. Servidor LLM local (llama-server)
        if not args.no_llm:
            if _is_llm_ready(llm_url):
                print(f"[Launcher] Reutilizando llama-server activo en {llm_url}.")
            else:
                llama_bin = shutil.which("llama-server")
                if not llama_bin:
                    print(
                        "[Launcher] Error: no se encontró 'llama-server' en PATH. "
                        "Instala llama.cpp o usa --no-llm.",
                        file=sys.stderr,
                    )
                    return 1

                model_path = args.model or (root / DEFAULT_LLM_MODEL)
                if not model_path.exists():
                    print(
                        f"[Launcher] Error: modelo GGUF no encontrado en {model_path}. "
                        "Ejecuta 'uv run python scripts/download_models.py'.",
                        file=sys.stderr,
                    )
                    return 1

                cmd = [
                    llama_bin,
                    "-m",
                    str(model_path),
                    "--host",
                    llm_host,
                    "--port",
                    str(llm_port),
                    "-ngl",
                    str(args.ngl),
                    "-c",
                    str(args.ctx_size),
                ]
                print(f"[Launcher] Iniciando llama-server en {llm_url}...")
                llm_out = None if args.verbose_llm else subprocess.DEVNULL
                llm_proc = subprocess.Popen(cmd, cwd=root, stdout=llm_out, stderr=llm_out)
                _wait_for_llm(llm_url, llm_proc)
                print(f"[Launcher] llama-server listo en {llm_url}.")

        # 2. Demonio de ejecución segura en Rust (kaelix-body)
        if not args.no_body:
            if _ping_ipc_socket(socket_path):
                print(f"[Launcher] Reutilizando kaelix-body activo en {socket_path}.")
            else:
                profile = "release" if args.release else "debug"
                exe_name = "kaelix-body.exe" if os.name == "nt" else "kaelix-body"
                body_dir = root / "body"
                body_bin = body_dir / "target" / profile / exe_name

                if not args.no_build or not body_bin.exists():
                    build_cmd = ["cargo", "build"]
                    if args.release:
                        build_cmd.append("--release")
                    print(f"[Launcher] Compilando kaelix-body ({profile})...")
                    subprocess.run(build_cmd, cwd=body_dir, check=True)

                print(f"[Launcher] Iniciando kaelix-body en {socket_path}...")
                body_proc = subprocess.Popen([str(body_bin)], cwd=root, env=env)
                _wait_for_body(socket_path, body_proc)

        # 3. Cerebro de IA en primer plano (kaelix-brain)
        uv_bin = shutil.which("uv")
        if not uv_bin:
            print("[Launcher] Error: no se encontró 'uv' en PATH.", file=sys.stderr)
            return 1

        print("[Launcher] Iniciando kaelix-brain...\n")
        brain_result = subprocess.run(
            [uv_bin, "run", "python", "-m", "kaelix_brain"],
            cwd=root / "brain",
            env=env,
        )
        return brain_result.returncode
    except KeyboardInterrupt:
        print("\n[Launcher] Interrupción recibida.")
        return 0
    except (FileNotFoundError, RuntimeError, TimeoutError, subprocess.CalledProcessError) as err:
        print(f"[Launcher] Error: {err}", file=sys.stderr)
        return 1
    finally:
        _stop_process("kaelix-body", body_proc)
        _stop_process("llama-server", llm_proc)


if __name__ == "__main__":
    raise SystemExit(main())
