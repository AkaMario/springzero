"""Aceptación del backend de Mario, según 001-spring-zero-mvp-tasks.md."""

import asyncio
import os
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import Barrier
from types import SimpleNamespace
from uuid import uuid4

import psycopg
import pytest
from dotenv import dotenv_values
from fastapi.testclient import TestClient
from mcp import Client as MCPClient
from mcp import StdioServerParameters
from mcp.types import TextContent

from app import db
from app.config import get_settings
from app.main import app
from app.mcp_server import mcp

ROOT = Path(__file__).resolve().parents[2]
client = TestClient(app)


def test_plantilla_configura_el_backend(monkeypatch, tmp_path):
    """T-02. La plantilla funciona desde un checkout sin configuración personal."""
    template = dotenv_values(ROOT / ".env.example")
    for key in ("DATABASE_URL", "GOOGLE_API_KEY", "GOOGLE_MODEL", "MEMORY_USER_ID"):
        assert template.get(key), f"Falta {key} en .env.example"
        monkeypatch.setenv(key, template[key])
    monkeypatch.chdir(tmp_path)
    get_settings.cache_clear()
    try:
        settings = get_settings()
        assert settings.google_api_key.get_secret_value() == template["GOOGLE_API_KEY"]
        assert settings.google_model == template["GOOGLE_MODEL"]
        assert settings.google_model.startswith("gemini-")
        assert settings.memory_user_id == template["MEMORY_USER_ID"]
        connection = psycopg.conninfo.conninfo_to_dict(settings.database_url.get_secret_value())
        assert connection["dbname"] == template["POSTGRES_DB"]
        assert connection["port"] == template["POSTGRES_PORT"]
        assert connection["user"] == template["POSTGRES_USER"]
        assert connection["password"] == template["POSTGRES_PASSWORD"]
    finally:
        get_settings.cache_clear()


@pytest.mark.parametrize(
    ("method", "path"),
    [
        ("POST", "/chat"),
        ("POST", "/remember"),
        ("POST", "/recall"),
        ("GET", "/memories"),
        ("DELETE", "/memories"),
    ],
)
def test_navegador_puede_llamar_al_contrato(method, path):
    """T-01/T-11. El método debe existir y permitir el preflight de la SPA."""
    assert method.lower() in client.get("/openapi.json").json()["paths"][path]
    response = client.options(
        path,
        headers={
            "Origin": "http://localhost:5173",
            "Access-Control-Request-Method": method,
            "Access-Control-Request-Headers": "Content-Type",
        },
    )
    assert response.status_code == 200
    assert response.headers["access-control-allow-origin"] in ("*", "http://localhost:5173")
    assert method in response.headers["access-control-allow-methods"].split(", ")


@pytest.mark.parametrize("use_memory", [True, False])
def test_chat_entrega_el_turno_al_agente(monkeypatch, use_memory):
    """T-13. El agente recibe la sesión, el mensaje y el modo elegidos por la SPA."""

    def chat(user_id, session_id, message, use_memory):
        return f"{user_id}/{session_id}: {message} (memoria={use_memory})"

    monkeypatch.setitem(sys.modules, "app.agent", SimpleNamespace(chat=chat))
    response = client.post(
        "/chat",
        json={
            "user_id": "ana",
            "session_id": "nueva",
            "message": "¿Dónde vivo?",
            "memory": use_memory,
        },
    )
    assert response.status_code == 200
    assert response.json() == {"reply": f"ana/nueva: ¿Dónde vivo? (memoria={use_memory})"}


@pytest.fixture(scope="module")
def postgres():
    """Arranca el servicio real del repositorio en un proyecto y volumen exclusivos."""
    if os.environ.get("TEST_POSTGRES_DOCKER") != "1":
        pytest.skip("Activa TEST_POSTGRES_DOCKER=1 para probar con Docker Compose")
    project = f"springzero-test-{uuid4().hex}"
    env = {
        **os.environ,
        "POSTGRES_PORT": "127.0.0.1:0",
        "POSTGRES_DB": "pruebas",
        "POSTGRES_USER": "pruebas",
        "POSTGRES_PASSWORD": "solo-pruebas",
    }

    def compose(*args):
        return subprocess.check_output(
            ["docker", "compose", "-p", project, "-f", "compose.yml", "--env-file", ".env.example", *args],
            cwd=ROOT,
            env=env,
            text=True,
            timeout=120,
        )

    def url():
        address = compose("port", "postgres", "5432").strip()
        return f"postgresql://pruebas:solo-pruebas@{address}/pruebas"

    try:
        compose("up", "-d", "--wait", "--wait-timeout", "60", "postgres")
        yield compose, url
    finally:
        compose("down", "--volumes")


@pytest.fixture
def database(postgres, monkeypatch):
    _, url = postgres
    monkeypatch.setenv("DATABASE_URL", url())
    monkeypatch.setenv("MEMORY_USER_ID", "mario-mcp")
    get_settings.cache_clear()
    try:
        yield
    finally:
        db.close_pool()
        get_settings.cache_clear()


def guardar_dato(conn, user, session, content, text):
    message = conn.execute(
        "INSERT INTO messages (user_id, session_id, role, content) VALUES (%s, %s, 'user', %s) RETURNING id",
        (user, session, content),
    ).fetchone()["id"]
    memory = conn.execute(
        "INSERT INTO memories (user_id, text, reason, source_message_id) "
        "VALUES (%s, %s, 'Declaración del usuario', %s) RETURNING id",
        (user, text, message),
    ).fetchone()["id"]
    return message, memory


def test_esquema_y_recuerdo_sobreviven_al_reinicio(postgres):
    """T-10. La inicialización de Compose funciona antes de arrancar FastAPI."""
    compose, url = postgres
    with psycopg.connect(url(), row_factory=psycopg.rows.dict_row) as conn:
        indexes = conn.execute(
            "SELECT indexname FROM pg_indexes WHERE schemaname = 'public' AND tablename = 'memories'"
        ).fetchall()
        assert {"memories_vigentes", "memories_search"} <= {row["indexname"] for row in indexes}
        _, memory = guardar_dato(conn, "persistencia", "s1", "Vivo en Cali", "Vive en Cali")
    compose("restart", "postgres")
    compose("up", "-d", "--wait", "--wait-timeout", "60", "postgres")
    with psycopg.connect(url()) as conn:
        assert conn.execute("SELECT text FROM memories WHERE id = %s", (memory,)).fetchone() == (
            "Vive en Cali",
        )


def test_panel_muestra_origen_y_reinicia_solo_al_usuario(database):
    """T-12. El panel vincula las dos versiones y el reinicio respeta al otro usuario."""
    with db.connection() as conn:
        _, old = guardar_dato(conn, "ana", "s1", "Vivo en Bogotá", "Vive en Bogotá")
        move, new = guardar_dato(conn, "ana", "s2", "Me mudé a Cartagena", "Vive en Cartagena")
        guardar_dato(conn, "luis", "s1", "Vivo en Cali", "Vive en Cali")
        conn.execute(
            "UPDATE memories SET valid_to = now(), closed_by_message_id = %s, "
            "close_reason = 'Mudanza', superseded_by = %s WHERE id = %s",
            (move, new, old),
        )

    def panel(user):
        result = client.get("/memories", params={"user_id": user})
        assert result.status_code == 200
        return result.json()

    records = {m["id"]: m for m in panel("ana")}
    assert set(records) == {old, new}
    previous, current = records[old], records[new]
    assert previous["source"]["content"] == "Vivo en Bogotá"
    assert previous["closed_by"] == current["source"]
    assert current["source"]["content"] == "Me mudé a Cartagena"
    assert current["source"]["created_at"]
    assert previous["superseded_by"] == new
    assert previous["close_reason"] == "Mudanza"
    assert previous["valid_to"]
    assert current["closed_by"] is current["valid_to"] is current["superseded_by"] is None
    before = panel("luis")
    assert [m["text"] for m in before] == ["Vive en Cali"]
    response = client.delete("/memories", params={"user_id": "ana"})
    assert response.status_code == 204
    assert response.content == b""
    assert panel("ana") == []
    assert panel("luis") == before
    with db.connection() as conn:
        rows = conn.execute(
            "SELECT user_id, content FROM messages WHERE user_id IN ('ana', 'luis')"
        ).fetchall()
        assert rows == [{"user_id": "luis", "content": "Vivo en Cali"}]


def test_http_y_mcp_comparten_memoria_del_usuario_configurado(database, monkeypatch):
    """T-13/T-14. Se sustituye el núcleo de Juan, manteniendo HTTP, MCP y Postgres reales."""

    def remember(user_id, session_id, role, content):
        assert role == "user"
        with db.connection() as conn:
            guardar_dato(conn, user_id, session_id, content, content)
        return [{"op": "ADD", "text": content}]

    def recall(user_id, query):
        return "\n".join(m["text"] for m in db.list_memories(user_id) if query in m["text"])

    monkeypatch.setitem(sys.modules, "app.memory", SimpleNamespace(remember=remember, recall=recall))
    for user, text in [("mario-mcp", "Hablo italiano"), ("vecino", "Hablo francés")]:
        result = client.post("/remember", json={"user_id": user, "text": text})
        assert result.status_code == 200
        assert result.json() == {"ops": [{"op": "ADD", "text": text}]}

    async def usar_agente():
        async with MCPClient(mcp) as agent:
            recalled = await agent.call_tool("recall", {"query": "Hablo"})
            assert recalled.content[0].text == "Hablo italiano"
            saved = await agent.call_tool("remember", {"text": "Toco el piano"})
            assert not saved.is_error

    asyncio.run(usar_agente())
    panel = client.get("/memories", params={"user_id": "mario-mcp"})
    assert panel.status_code == 200
    assert {m["source"]["content"] for m in panel.json()} == {"Hablo italiano", "Toco el piano"}
    result = client.post("/recall", json={"user_id": "mario-mcp", "query": "piano"})
    assert result.status_code == 200
    assert result.json() == {"context": "Toco el piano"}


def leer_panel(user):
    response = client.get("/memories", params={"user_id": user})
    assert response.status_code == 200
    return response.json()


def test_reinicio_revierte_si_falla_el_borrado_de_mensajes(database, monkeypatch):
    """T-12. Una segunda conexión impide borrar mensajes después de borrar recuerdos."""
    user = "reinicio-interrumpido"
    monkeypatch.setenv("DB_STATEMENT_TIMEOUT_MS", "500")
    with db.connection() as conn:
        source, _ = guardar_dato(conn, user, "s1", "Hablo portugués", "Habla portugués")
    before = leer_panel(user)
    assert len(before) == 1
    with db.connection() as locker:
        # SHARE permite leer y deja borrar memories, pero impide el DELETE de messages.
        locker.execute("LOCK TABLE messages IN SHARE MODE")
        failed = client.delete("/memories", params={"user_id": user})
        assert failed.status_code == 503

    assert leer_panel(user) == before
    with db.connection() as conn:
        assert conn.execute("SELECT id FROM messages WHERE user_id = %s", (user,)).fetchall() == [
            {"id": source}
        ]
    retry = client.delete("/memories", params={"user_id": user})
    assert retry.status_code == 204
    assert leer_panel(user) == []
    with db.connection() as conn:
        assert conn.execute("SELECT id FROM messages WHERE id = %s", (source,)).fetchone() is None


def test_lecturas_y_reinicios_concurrentes_por_usuario(database):
    """T-12. Dos reinicios simultáneos y cuatro lecturas comparten sesión y textos."""
    target, neighbor = "maría", "maría.2"
    with db.connection() as conn:
        for user in (target, neighbor):
            for i in range(24):
                guardar_dato(conn, user, "compartida", f"Mensaje {i}", f"Dato {i}")
    expected = {user: leer_panel(user) for user in (target, neighbor)}
    assert all(len(rows) == 24 for rows in expected.values())
    assert {row["id"] for row in expected[target]}.isdisjoint(row["id"] for row in expected[neighbor])

    calls = [("DELETE", target), ("GET", neighbor), ("GET", target)] * 2
    start = Barrier(len(calls), timeout=15)

    def request(call):
        method, user = call
        start.wait()
        return client.request(method, "/memories", params={"user_id": user})

    with ThreadPoolExecutor(max_workers=len(calls)) as workers:
        responses = list(workers.map(request, calls))
    for (method, user), response in zip(calls, responses, strict=True):
        if method == "DELETE":
            assert (response.status_code, response.content) == (204, b"")
        else:
            assert response.status_code == 200
            if user == target:
                assert response.json() in (expected[target], [])
            else:
                assert response.json() == expected[neighbor]
    assert leer_panel(target) == []
    assert leer_panel(neighbor) == expected[neighbor]


def test_panel_con_mil_vigentes_conserva_el_historial_y_su_origen(database):
    """T-12/RF-10.2. El historial debe seguir accesible cuando crecen los vigentes."""
    user = "historial-extenso"
    with db.connection() as conn:
        _, old = guardar_dato(conn, user, "s1", "Vivo en Bogotá", "Vive en Bogotá")
        move, current = guardar_dato(conn, user, "s2", "Me mudé a Cali", "Vive en Cali")
        conn.execute(
            "UPDATE memories SET valid_to = now(), superseded_by = %s, closed_by_message_id = %s, "
            "close_reason = 'Mudanza' WHERE id = %s",
            (current, move, old),
        )
        conn.execute(
            """WITH nuevos AS (
                   INSERT INTO messages (user_id, session_id, role, content)
                   SELECT %s, 's3', 'user', 'Dato ' || n FROM generate_series(1, 999) AS n
                   RETURNING id, user_id, content
               )
               INSERT INTO memories (user_id, text, reason, source_message_id)
               SELECT user_id, content, 'Declaración del usuario', id FROM nuevos""",
            (user,),
        )
    panel = leer_panel(user)
    assert sum(m["valid_to"] is None for m in panel) == 1000
    history = {m["id"]: m for m in panel if m["valid_to"] is not None}
    assert old in history, f"GET /memories devolvió {len(panel)} filas y omitió el recuerdo reemplazado"
    assert history[old]["superseded_by"] == current
    assert history[old]["source"]["content"] == "Vivo en Bogotá"
    assert history[old]["closed_by"]["content"] == "Me mudé a Cali"


def test_agente_mcp_stdio_consulta_memoria_real_y_observa_reinicio(database, postgres):
    """T-14. Un agente en otro proceso lee datos propios y observa su borrado por HTTP."""
    _, url = postgres
    user = "agente-externo"
    with db.connection() as conn:
        guardar_dato(conn, user, "s1", "Mi proyecto es Níspero", "El proyecto se llama Níspero")
        guardar_dato(conn, "otro-agente", "s1", "Mi proyecto es Guayaba", "El proyecto se llama Guayaba")
    server = StdioServerParameters(
        command=sys.executable,
        args=["-m", "app.mcp_server"],
        cwd=ROOT / "back",
        env={
            "DATABASE_URL": url(),
            "MEMORY_USER_ID": user,
            "GOOGLE_API_KEY": "",
            "LLM_BASE_URL": "http://127.0.0.1:1",
            "PYTHONDONTWRITEBYTECODE": "1",
        },
    )

    async def consultar():
        async with MCPClient(server, read_timeout_seconds=15) as agent:

            async def recall():
                result = await agent.call_tool("recall", {"query": "proyecto"})
                assert not result.is_error
                return "\n".join(item.text for item in result.content if isinstance(item, TextContent))

            before = await recall()
            reset = client.delete("/memories", params={"user_id": user})
            after = await recall()
            with db.connection() as conn:
                guardar_dato(conn, user, "s2", "Mi proyecto es Cedro", "El proyecto se llama Cedro")
            return before, reset, after, await recall()

    before, reset, after, refreshed = asyncio.run(consultar())
    assert "Níspero" in before, f"MCP no recuperó el dato sembrado en PostgreSQL: {before}"
    assert reset.status_code == 204
    assert after.strip()
    assert "Níspero" not in after
    assert "Cedro" in refreshed and "Níspero" not in refreshed
    assert all("Guayaba" not in context for context in (before, after, refreshed))
