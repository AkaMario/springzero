"""Adaptador entre las fachadas (API y MCP) y el núcleo de Back A (Juan).

Contrato que se espera del núcleo (plan §2):
    app/memory.py  remember(user_id, session_id, role, content) -> list[dict]   # ops aplicadas
                   recall(user_id, query="") -> str                             # contexto VIGENTE/HISTORIAL
    app/agent.py   chat(user_id, session_id, message, use_memory=True) -> str   # avisos RF-13 dentro del texto

Mientras esos módulos no existan:
- `chat` devuelve una respuesta de ejemplo, marcada como tal (T-11), para el front.
- `recall` lee la memoria real de Postgres (vigentes + historial). Nunca datos
  inventados: un agente externo podría tomarlos como ciertos.
- `remember` lanza `CoreUnavailable`: sin reconciliador no se puede guardar bien.
En cuanto existen, se usan sin tocar la API (T-13).
"""

import importlib
import logging
from types import ModuleType
from typing import Any

from app import db

log = logging.getLogger(__name__)


class CoreUnavailable(RuntimeError):
    """El núcleo de memoria (Back A) todavía no está disponible."""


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
        raise CoreUnavailable("El reconciliador aún no está disponible.")
    return memory.remember(user_id, session_id, "user", content)


def recall(user_id: str, query: str = "") -> str:
    memory = _memory()
    if memory is None:
        return _context_from_db(user_id)
    return memory.recall(user_id, query)


def _context_from_db(user_id: str) -> str:
    """Contexto con el formato del plan §3, leído directamente de la base."""
    rows = db.list_memories(user_id)
    current = [f"- {m['text']} (desde {m['valid_from']:%Y-%m-%d})" for m in rows if m["valid_to"] is None]
    past = [
        f"- {m['text']} ({m['valid_from']:%Y-%m-%d} a {m['valid_to']:%Y-%m-%d})"
        for m in rows
        if m["valid_to"] is not None
    ]
    parts = []
    if current:
        parts += ["VIGENTE:", *current]
    if past:
        parts += ["HISTORIAL (ya no es cierto):", *past]
    return "\n".join(parts)
