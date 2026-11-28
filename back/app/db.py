"""Acceso a PostgreSQL: pool de conexiones, esquema y consultas del panel.

Lo usan la API, el servidor MCP y el núcleo de memoria (`memory.py`):
    from app.db import connection
    with connection() as conn:   # transacción: commit al salir, rollback si hay error
        conn.execute(...)
"""

import logging
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Any

import psycopg
from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool

from app.config import get_settings

log = logging.getLogger(__name__)

SCHEMA_FILE = Path(__file__).resolve().parent.parent / "sql" / "01-schema.sql"
_SCHEMA_LOCK = 72_001  # clave del advisory lock para aplicar el esquema una sola vez

_pool: ConnectionPool | None = None


def open_pool() -> ConnectionPool:
    """Abre el pool sin bloquear: si la base no está, la app arranca igual (RF-13.1)."""
    global _pool
    if _pool is None:
        s = get_settings()
        _pool = ConnectionPool(
            s.database_url.get_secret_value(),
            min_size=s.db_pool_min,
            max_size=s.db_pool_max,
            kwargs={
                "row_factory": dict_row,
                "options": f"-c statement_timeout={s.db_statement_timeout_ms}",
                "application_name": "springzero",
            },
            timeout=5,
            open=False,
        )
        _pool.open(wait=False)
    return _pool


def close_pool() -> None:
    global _pool
    if _pool is not None:
        _pool.close()
        _pool = None


@contextmanager
def connection() -> Iterator[psycopg.Connection[dict[str, Any]]]:
    """Conexión del pool dentro de una transacción."""
    with open_pool().connection() as conn:
        yield conn


def ensure_schema() -> None:
    """Aplica el esquema de forma idempotente; varios workers a la vez no chocan."""
    sql = SCHEMA_FILE.read_text(encoding="utf-8")
    with connection() as conn:
        conn.execute("SELECT pg_advisory_xact_lock(%s)", (_SCHEMA_LOCK,))
        conn.execute(sql)


def ping() -> bool:
    try:
        with connection() as conn:
            conn.execute("SELECT 1")
        return True
    except Exception:  # noqa: BLE001 - solo informa disponibilidad
        return False


# ---------- Panel (T-12) ----------

# Vigentes e historial con límites independientes: que crezcan los vigentes nunca
# oculta el historial (RF-10.2). Cada rama usa su índice (memories_vigentes / memories_user).
_LIST_SQL = """
WITH sel AS (
  (SELECT * FROM memories WHERE user_id = %(u)s AND valid_to IS NULL
   ORDER BY valid_from DESC, id DESC LIMIT %(n)s)
  UNION ALL
  (SELECT * FROM memories WHERE user_id = %(u)s AND valid_to IS NOT NULL
   ORDER BY valid_from DESC, id DESC LIMIT %(n)s)
)
SELECT m.id, m.text, m.reason, m.valid_from, m.valid_to, m.close_reason, m.superseded_by,
       s.content AS source_content, s.created_at AS source_created_at,
       c.content AS closed_content, c.created_at AS closed_created_at
FROM sel m
JOIN messages s      ON s.id = m.source_message_id
LEFT JOIN messages c ON c.id = m.closed_by_message_id
ORDER BY (m.valid_to IS NULL) DESC, m.valid_from DESC, m.id DESC
"""

LIST_LIMIT_PER_SECTION = 5000  # muy por encima de RNF-7 (200 vigentes por usuario)


def list_memories(user_id: str, limit: int = LIST_LIMIT_PER_SECTION) -> list[dict[str, Any]]:
    """Recuerdos vigentes e historial de un usuario, con la forma `Memory` del contrato."""
    with connection() as conn:
        rows = conn.execute(_LIST_SQL, {"u": user_id, "n": limit}).fetchall()
    return [
        {
            "id": r["id"],
            "text": r["text"],
            "reason": r["reason"],
            "valid_from": r["valid_from"],
            "valid_to": r["valid_to"],
            "close_reason": r["close_reason"],
            "superseded_by": r["superseded_by"],
            "source": {"content": r["source_content"], "created_at": r["source_created_at"]},
            "closed_by": (
                {"content": r["closed_content"], "created_at": r["closed_created_at"]}
                if r["closed_created_at"] is not None
                else None
            ),
        }
        for r in rows
    ]


def reset_user(user_id: str) -> None:
    """Borra definitivamente recuerdos, historial y mensajes de un usuario (RF-11.2, RF-11.3).

    Una sola transacción: o se borra todo o nada.
    """
    with connection() as conn:
        conn.execute("DELETE FROM memories WHERE user_id = %s", (user_id,))
        conn.execute("DELETE FROM messages WHERE user_id = %s", (user_id,))
