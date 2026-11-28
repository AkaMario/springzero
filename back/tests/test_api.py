from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_health():
    assert client.get("/health").json() == {"status": "ok"}


def test_user_id_invalido_rechazado():
    r = client.get("/memories", params={"user_id": "x'; DROP TABLE memories;--"})
    assert r.status_code == 422


def test_chat_valida_longitud():
    r = client.post("/chat", json={"user_id": "ana", "session_id": "s1", "message": "", "memory": True})
    assert r.status_code == 422


def test_cors_abierto():
    r = client.options(
        "/chat",
        headers={"Origin": "http://localhost:5173", "Access-Control-Request-Method": "POST"},
    )
    assert r.headers.get("access-control-allow-origin") == "*"


def test_admin_snapshot_desactivado_sin_token():
    assert client.post("/analytics/snapshot").status_code == 404


def test_mcp_http_lista_herramientas_y_responde_recall(monkeypatch):
    from app import core

    monkeypatch.setattr(core, "recall", lambda user, query="": f"VIGENTE:\n- dato de {user}")
    with TestClient(app, base_url="http://localhost:8000") as c:
        headers = {"Accept": "application/json, text/event-stream", "Content-Type": "application/json"}
        init = c.post("/mcp", headers=headers, json={
            "jsonrpc": "2.0", "id": 1, "method": "initialize",
            "params": {"protocolVersion": "2025-06-18", "capabilities": {},
                       "clientInfo": {"name": "test", "version": "0"}},
        })
        assert init.status_code == 200, init.text
        tools = c.post("/mcp", headers=headers, json={"jsonrpc": "2.0", "id": 2, "method": "tools/list"})
        assert {t["name"] for t in tools.json()["result"]["tools"]} == {"remember", "recall"}
        call = c.post("/mcp", headers=headers, json={
            "jsonrpc": "2.0", "id": 3, "method": "tools/call", "params": {"name": "recall", "arguments": {}},
        })
        assert "dato de" in call.json()["result"]["content"][0]["text"]
        bad = c.post("/mcp", headers={**headers, "Host": "evil.example"}, json={"jsonrpc": "2.0", "id": 4,
                                                                              "method": "tools/list"})
        assert bad.status_code in (400, 403, 421)
        assert c.get("/mcp/info").json()["tools"] == ["remember", "recall"]
