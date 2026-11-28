"""Punto de entrada HTTP de SpringZero."""

import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI, Response
from fastapi.concurrency import run_in_threadpool
from fastapi.middleware.cors import CORSMiddleware

from app import analytics, api, core, db, mcp_server
from app.config import get_settings

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
log = logging.getLogger("springzero")


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    db.open_pool()
    try:
        await run_in_threadpool(db.ensure_schema)
    except Exception as exc:  # noqa: BLE001 - la API arranca aunque la base no esté (RF-13.1)
        log.warning("No se pudo aplicar el esquema al arrancar: %s", type(exc).__name__)
    log.info("Núcleo de memoria %s", "conectado" if core.core_ready() else "pendiente: respuestas de ejemplo")
    async with mcp_server.mcp.session_manager.run():  # MCP por HTTP en /mcp
        yield
    db.close_pool()


settings = get_settings()
app = FastAPI(title="SpringZero", version="0.1.0", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_methods=["GET", "POST", "DELETE"],
    allow_headers=["Content-Type", "X-Admin-Token", "Accept", "Mcp-Session-Id", "Mcp-Protocol-Version"],
    expose_headers=["Mcp-Session-Id"],
)


@app.middleware("http")
async def security_headers(request, call_next):
    response = await call_next(request)
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("Referrer-Policy", "no-referrer")
    return response


@app.get("/health", tags=["ops"])
def health() -> dict[str, str]:
    """Vivo: el proceso responde."""
    return {"status": "ok"}


@app.get("/ready", tags=["ops"])
async def ready(response: Response) -> dict[str, object]:
    """Listo: la base responde y se sabe si el núcleo está conectado."""
    database = await run_in_threadpool(db.ping)
    if not database:
        response.status_code = 503
    return {"database": database, "core": core.core_ready()}


app.include_router(api.router)
app.include_router(analytics.router)
app.router.routes.extend(mcp_server.http_routes(settings.cors_origin_list))


@app.get("/mcp/info", tags=["mcp"])
def mcp_info() -> dict[str, object]:
    """Datos para que la web muestre cómo conectar un agente externo."""
    return {
        "name": "SpringZero",
        "transport": "streamable-http",
        "path": "/mcp",
        "user_id": get_settings().memory_user_id,
        "tools": ["remember", "recall"],
    }
