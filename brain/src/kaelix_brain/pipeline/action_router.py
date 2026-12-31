import json
from collections.abc import Callable, Iterable, Iterator

from pydantic import ValidationError

from kaelix_brain.ipc.protocol import (
    BodyClientPort,
    CommandRequest,
    CommandResponse,
)

DENIED_VOICE_MESSAGE = "Todavía no tengo permiso para realizar esa acción."
ERROR_VOICE_MESSAGE = "Hubo un problema al ejecutar esa acción en el sistema."

TOOLS_SYSTEM_PROMPT = (
    "Eres Kaelix, un asistente de voz local en español. "
    "Responde de forma natural, breve (1 a 2 frases) y sin formato Markdown.\n"
    "Tienes acceso a acciones del sistema operativo mediante el demonio local. "
    "SOLO cuando el usuario pida explícitamente una de estas acciones, responde "
    "ÚNICAMENTE con un objeto JSON en una sola línea (sin texto extra ni backticks):\n"
    "- Hora o fecha actual (field: time, date, all): "
    '{"action": "get_datetime", "params": {"field": "time"}}\n'
    "- Estado del equipo (metric: battery, memory, cpu, all): "
    '{"action": "system_status", "params": {"metric": "all"}}\n'
    '- Info de hardware (SO, arquitectura, hilos): {"action": "system_info", "params": {}}\n'
    "- Consultar volumen actual: "
    '{"action": "media_control", "params": {"command": "get_volume"}}\n'
    "- Control multimedia (command: play_pause, next, previous, mute): "
    '{"action": "media_control", "params": {"command": "mute"}}\n'
    "- Subir volumen (step opcional de 1 a 50): "
    '{"action": "media_control", "params": {"command": "volume_up", "step": 10}}\n'
    "- Bajar volumen (step opcional de 1 a 50): "
    '{"action": "media_control", "params": {"command": "volume_down", "step": 10}}\n'
    "- Fijar volumen exacto (level de 0 a 100): "
    '{"action": "media_control", "params": {"command": "set_volume", "level": 50}}\n'
    "- Abrir app (app: terminal, browser, files, editor): "
    '{"action": "open_app", "params": {"app": "terminal"}}\n'
    "- Abrir sitio web HTTPS: "
    '{"action": "open_url", "params": {"url": "https://www.youtube.com"}}\n'
    "- Buscar en internet: "
    '{"action": "open_url", "params": {"query": "noticias de tecnologia"}}\n'
    "Si el usuario pide una acción que NO está en esta lista (por ejemplo cerrar "
    "aplicaciones o apagar el equipo), responde en texto plano explicando que aún "
    "no puedes hacerlo; nunca inventes comandos JSON.\n"
    "Para cualquier otra conversación normal, responde en español en texto plano "
    "y nunca empieces tu respuesta con '{'."
)



class ActionRouter:
    """Intercepta comandos JSON del LLM hacia body sin frenar el streaming normal."""

    def __init__(self, body_client: BodyClientPort | None = None) -> None:
        self._body_client = body_client

    def process_stream(
        self,
        tokens: Iterable[str],
        on_action: Callable[[CommandRequest, CommandResponse], None] | None = None,
        on_parse_error: Callable[[str], None] | None = None,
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
            yield self._execute_json(raw_json, on_action, on_parse_error)
            return

        yield from pending

    def _execute_json(
        self,
        raw_json: str,
        on_action: Callable[[CommandRequest, CommandResponse], None] | None,
        on_parse_error: Callable[[str], None] | None,
    ) -> str:
        assert self._body_client is not None
        try:
            payload, _ = json.JSONDecoder().raw_decode(raw_json)
            if not isinstance(payload, dict) or "action" not in payload:
                if on_parse_error is not None:
                    on_parse_error(raw_json)
                return "No pude interpretar la acción solicitada."
            request = CommandRequest(
                action=payload["action"],
                params=payload.get("params") or {},
            )
        except json.JSONDecodeError:
            if on_parse_error is not None:
                on_parse_error(raw_json)
            return "No pude interpretar la acción solicitada."
        except ValidationError:
            return DENIED_VOICE_MESSAGE

        try:
            response = self._body_client.send(request)
        except OSError:
            return "El demonio del sistema no está activo en este momento."

        if on_action is not None:
            on_action(request, response)

        if response.status == "denied":
            return DENIED_VOICE_MESSAGE
        if response.status == "error":
            return ERROR_VOICE_MESSAGE
        return response.message
