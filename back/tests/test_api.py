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
