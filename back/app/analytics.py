"""Analítica con Trino: fuera del camino caliente del chat.

- Postgres atiende la memoria (transacciones, latencia baja).
- Trino consulta Postgres sin cargarlo con lógica de agregación en la API y
  guarda series de métricas en Iceberg sobre MinIO, que escalan sin tocar la base.
- Al lake solo llegan agregados anónimos: nunca texto ni identificadores de
  usuarios, para que el reinicio (RF-11.2) siga borrando todo de verdad.
"""

import logging
import secrets
from typing import Annotated, Any

import trino
from fastapi import APIRouter, Header, HTTPException, status
from fastapi.concurrency import run_in_threadpool

from app.config import get_settings

log = logging.getLogger(__name__)
router = APIRouter(prefix="/analytics", tags=["analytics"])

_CURRENT_SQL = """
SELECT
  (SELECT count(DISTINCT user_id) FROM postgres.public.memories)                 AS users,
  count_if(valid_to IS NULL)                                                     AS vigentes,
  count_if(valid_to IS NOT NULL AND superseded_by IS NOT NULL)                   AS reemplazados,
  count_if(valid_to IS NOT NULL AND superseded_by IS NULL)                       AS retirados,
  (SELECT count(*) FROM postgres.public.messages)                                AS mensajes
FROM postgres.public.memories
"""

_LAKE_DDL = (
    "CREATE SCHEMA IF NOT EXISTS iceberg.springzero",
    """CREATE TABLE IF NOT EXISTS iceberg.springzero.metrics_snapshots (
         captured_at timestamp(6) with time zone,
         users bigint, vigentes bigint, reemplazados bigint, retirados bigint, mensajes bigint
       ) WITH (partitioning = ARRAY['day(captured_at)'])""",
)

_SNAPSHOT_SQL = f"""
INSERT INTO iceberg.springzero.metrics_snapshots
SELECT current_timestamp, users, vigentes, reemplazados, retirados, mensajes
FROM ({_CURRENT_SQL})
"""

_HISTORY_SQL = """
SELECT captured_at, users, vigentes, reemplazados, retirados, mensajes
FROM iceberg.springzero.metrics_snapshots
ORDER BY captured_at DESC
LIMIT 500
"""


def query(sql: str, params: list[Any] | None = None) -> list[dict[str, Any]]:
    """Ejecuta SQL en Trino. Los parámetros van con `?` (nunca concatenados)."""
    s = get_settings()
    conn = trino.dbapi.connect(
        host=s.trino_host, port=s.trino_port, user=s.trino_user,
        http_scheme="http", request_timeout=15,
    )
    try:
        cur = conn.cursor()
        cur.execute(sql, params) if params else cur.execute(sql)
        rows = cur.fetchall()
        cols = [d[0] for d in cur.description or []]
        return [dict(zip(cols, r, strict=True)) for r in rows]
    finally:
        conn.close()


def current_metrics() -> dict[str, Any]:
    return query(_CURRENT_SQL)[0]


def snapshot() -> dict[str, Any]:
    for ddl in _LAKE_DDL:
        query(ddl)
    query(_SNAPSHOT_SQL)
    return current_metrics()


def history() -> list[dict[str, Any]]:
    return query(_HISTORY_SQL)


def _require_admin(token: str | None) -> None:
    expected = get_settings().admin_token.get_secret_value()
    if not expected:
        raise HTTPException(status.HTTP_404_NOT_FOUND)
    if not token or not secrets.compare_digest(token, expected):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Token inválido.")


async def _run(fn, *args):
    try:
        return await run_in_threadpool(fn, *args)
    except HTTPException:
        raise
    except Exception:
        log.exception("Trino no respondió")
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "La analítica no está disponible.") from None


@router.get("/summary")
async def summary() -> dict[str, Any]:
    """Estado global y anónimo de la memoria, calculado por Trino sobre Postgres."""
    return await _run(current_metrics)


@router.get("/history")
async def metrics_history() -> list[dict[str, Any]]:
    """Serie de snapshots guardada en Iceberg (MinIO)."""
    return await _run(history)


@router.post("/snapshot")
async def take_snapshot(x_admin_token: Annotated[str | None, Header()] = None) -> dict[str, Any]:
    """Guarda en Iceberg un snapshot de las métricas actuales. Requiere ADMIN_TOKEN."""
    _require_admin(x_admin_token)
    return await _run(snapshot)
