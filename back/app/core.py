"""Adaptador entre las fachadas (API y MCP) y el núcleo de Back A (Juan).

Contrato que se espera del núcleo (plan §2):
    app/memory.py  remember(user_id, session_id, role, content) -> list[dict]   # ops aplicadas
                   recall(user_id, query="") -> str                             # contexto VIGENTE/HISTORIAL
    app/agent.py   chat(user_id, session_id, message, use_memory=True) -> str   # avisos RF-13 dentro del texto

Mientras esos módulos no existan, se devuelven respuestas fijas (T-11) para que
el front pueda trabajar. En cuanto existen, se usan sin tocar la API (T-13).
"""

import importlib
import logging
from types import ModuleType
from typing import Any

log = logging.getLogger(__name__)


def _load(name: str) -> ModuleType | None:
    try:
        return importlib.import_module(f"app.{name}")
    except ModuleNotFoundError as exc:
        if exc.name == f"app.{name}":
            return None
        raise  # el módulo existe pero le falta una dependencia: que se vea


def _memory() -> ModuleType | None:
    return _load("memory")


def _agent() -> ModuleType | None:
    return _load("agent")


def core_ready() -> bool:
    return _memory() is not None and _agent() is not None


_STUB_CONTEXT = (
    "VIGENTE:\n"
    "- El presupuesto del proyecto Andina es de 10 millones (desde 2026-11-20)\n"
    "- El usuario vive en Cartagena (desde 2026-11-28)\n"
    "HISTORIAL (ya no es cierto):\n"
    "- El usuario vive en Bogotá (2026-11-20 a 2026-11-28)"
)


def chat(user_id: str, session_id: str, message: str, use_memory: bool) -> str:
    agent = _agent()
    if agent is None:
        return (
            "[respuesta de ejemplo] Vives en Cartagena."
            if use_memory
            else "[respuesta de ejemplo] No tengo información sobre dónde vives."
        )
    return agent.chat(user_id, session_id, message, use_memory=use_memory)


def remember(user_id: str, session_id: str, content: str) -> list[dict[str, Any]]:
    memory = _memory()
    if memory is None:
        return [{"op": "ADD", "text": content, "reason": "[ejemplo] Información durable nueva"}]
    return memory.remember(user_id, session_id, "user", content)


def recall(user_id: str, query: str = "") -> str:
    memory = _memory()
    if memory is None:
        return _STUB_CONTEXT
    return memory.recall(user_id, query)
