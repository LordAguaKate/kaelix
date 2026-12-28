import json
from collections.abc import Callable, Iterable, Iterator

from pydantic import ValidationError

from kaelix_brain.ipc.protocol import (
    BodyClientPort,
    CommandRequest,
    CommandResponse,
)

TOOLS_SYSTEM_PROMPT = (
    "Eres Kaelix, un asistente de voz local en español. "
    "Responde de forma natural, breve (1 a 2 frases) y sin formato Markdown.\n"
    "Tienes acceso a acciones del sistema operativo mediante el demonio local. "
    "SOLO cuando el usuario pida explícitamente una de estas acciones, responde "
    "ÚNICAMENTE con un objeto JSON en una sola línea (sin texto extra ni backticks):\n"
    '- Comprobar demonio: {"action": "ping", "params": {}}\n'
    '- Info del sistema (SO, CPU): {"action": "system_info", "params": {}}\n'
    "- Control multimedia (command: play_pause, next, previous, volume_up, "
    'volume_down, mute): {"action": "media_control", "params": {"command": "mute"}}\n'
    "- Abrir app (app: terminal, browser, files, editor): "
    '{"action": "open_app", "params": {"app": "terminal"}}\n'
    "Para cualquier otra pregunta o conversación normal, responde en español "
    "en texto plano y nunca empieces tu respuesta con '{'."
)


class ActionRouter:
    """Intercepta comandos JSON del LLM hacia body sin frenar el streaming normal."""

    def __init__(self, body_client: BodyClientPort | None = None) -> None:
        self._body_client = body_client

    def process_stream(
        self,
        tokens: Iterable[str],
        on_action: Callable[[CommandRequest, CommandResponse], None] | None = None,
    ) -> Iterator[str]:
        iterator = iter(tokens)
        pending: list[str] = []

        for token in iterator:
            stripped = token.lstrip()
            if not stripped:
                pending.append(token)
                continue

            if self._body_client is None or not stripped.startswith("{"):
                yield from pending
                yield token
                yield from iterator
                return

            raw_json = "".join([*pending, token, *iterator]).strip()
            yield self._execute_json(raw_json, on_action)
            return

        yield from pending

    def _execute_json(
        self,
        raw_json: str,
        on_action: Callable[[CommandRequest, CommandResponse], None] | None,
    ) -> str:
        assert self._body_client is not None
        try:
            payload = json.loads(raw_json)
            if not isinstance(payload, dict) or "action" not in payload:
                return "No pude interpretar la acción solicitada."
            request = CommandRequest(
                action=payload["action"],
                params=payload.get("params") or {},
            )
        except json.JSONDecodeError:
            return "No pude interpretar la acción solicitada."
        except ValidationError:
            return "Esa acción no está permitida por seguridad."

        try:
            response = self._body_client.send(request)
        except OSError:
            return "El demonio del sistema no está activo en este momento."

        if on_action is not None:
            on_action(request, response)
        return response.message
