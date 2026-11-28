"""Fachada MCP para agentes externos (T-14, RF-9).

Mismas funciones del núcleo y misma base que la API (plan D-8): lo que un agente
guarda aparece en el panel y en los demás agentes del mismo usuario.

    python -m app.mcp_server            # stdio (Claude Desktop, Claude Code, etc.)
    python -m app.mcp_server --http     # streamable HTTP en MCP_HOST:MCP_PORT (por defecto 127.0.0.1:8001)

Además, la API lo sirve en http://<api>/mcp (ver `http_routes`), así que con el
stack levantado basta con:  claude mcp add --transport http springzero http://localhost:8000/mcp
"""

import os
import sys

from mcp.server.mcpserver import MCPServer
from mcp.server.transport_security import TransportSecuritySettings

from app import core, db
from app.config import get_settings

mcp = MCPServer(
    "SpringZero",
    instructions=(
        "Memoria persistente del usuario. Usa `recall` al empezar para conocer lo que es vigente "
        "y `remember` con lo que diga el usuario (nunca con tus propias respuestas)."
    ),
)

MAX_LEN = 4000


def _user() -> str:
    return get_settings().memory_user_id


@mcp.tool()
def remember(text: str) -> str:
    """Guarda lo que dijo el usuario. Aplica las mismas reglas que el chat: añade, reemplaza o retira."""
    if not text.strip() or len(text) > MAX_LEN:
        return f"El texto debe tener entre 1 y {MAX_LEN} caracteres."
    try:
        ops = core.remember(_user(), "mcp", text)
    except Exception:  # noqa: BLE001
        return "No se pudo guardar: la memoria no está disponible en este momento."
    return f"Operaciones aplicadas: {ops}" if ops else "No había nada nuevo que recordar."


@mcp.tool()
def recall(query: str = "") -> str:
    """Devuelve lo que se sabe del usuario: VIGENTE e HISTORIAL (lo que ya no es cierto)."""
    try:
        context = core.recall(_user(), query[:MAX_LEN])
    except Exception:  # noqa: BLE001
        return "No se pudo recuperar la memoria en este momento."
    return context or "No hay recuerdos de este usuario."


def http_routes(cors_origins: list[str]) -> list:
    """Rutas de streamable HTTP para montarlas en la API (sin estado, respuestas JSON)."""
    hosts = ["localhost", "127.0.0.1", "app", *filter(None, os.getenv("MCP_ALLOWED_HOSTS", "").split(","))]
    origins = (
        [f"http://{h}:*" for h in ("localhost", "127.0.0.1")]
        if "*" in cors_origins
        else cors_origins
    )
    app = mcp.streamable_http_app(
        streamable_http_path="/mcp",
        stateless_http=True,
        json_response=True,
        transport_security=TransportSecuritySettings(
            enable_dns_rebinding_protection=True,
            allowed_hosts=[*hosts, *(f"{h}:*" for h in hosts)],
            allowed_origins=origins,
        ),
    )
    return list(app.routes)


def main() -> None:
    db.open_pool()
    try:
        if "--http" in sys.argv:
            mcp.run("streamable-http", host=os.getenv("MCP_HOST", "127.0.0.1"), port=int(os.getenv("MCP_PORT", "8001")))
        else:
            mcp.run("stdio")
    finally:
        db.close_pool()


if __name__ == "__main__":
    main()
