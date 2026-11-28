"""T-21 contra PostgreSQL real, con el modelo simulado (cero llamadas a la API)."""

import json
import uuid

import pytest

from app import db, memory


@pytest.fixture
def user(monkeypatch):
    if not db.ping():
        pytest.skip("PostgreSQL no disponible (DATABASE_URL)")
    db.ensure_schema()
    uid = f"test-{uuid.uuid4().hex[:8]}"
    yield uid
    db.reset_user(uid)


def fake_llm(monkeypatch, ops):
    monkeypatch.setattr(memory, "llm", lambda *a, **k: json.dumps({"ops": ops}))


def rows(uid):
    with db.connection() as conn:
        mems = conn.execute("SELECT * FROM memories WHERE user_id = %s ORDER BY id", (uid,)).fetchall()
        msgs = conn.execute("SELECT count(*) AS n FROM messages WHERE user_id = %s", (uid,)).fetchone()["n"]
    return mems, msgs


def test_replace_cierra_y_vincula(user, monkeypatch):
    fake_llm(monkeypatch, [{"op": "ADD", "text": "El usuario vive en Bogotá", "reason": "nuevo"}])
    memory.remember(user, "s1", "user", "Vivo en Bogotá")
    bogota = rows(user)[0][0]

    fake_llm(monkeypatch, [{"op": "REPLACE", "id": bogota["id"], "text": "El usuario vive en Cartagena",
                            "reason": "se mudó"}])
    memory.remember(user, "s1", "user", "Me mudé a Cartagena")
    (old, new), msgs = rows(user)

    assert msgs == 2
    assert old["valid_to"] is not None and old["closed_by_message_id"] == new["source_message_id"]
    assert old["superseded_by"] == new["id"] and old["close_reason"] == "se mudó"
    assert new["valid_to"] is None and new["text"] == "El usuario vive en Cartagena"


def test_id_inexistente_no_cambia_nada(user, monkeypatch):
    fake_llm(monkeypatch, [{"op": "ADD", "text": "A", "reason": "r"}])
    memory.remember(user, "s1", "user", "A")
    before = rows(user)

    fake_llm(monkeypatch, [{"op": "ADD", "text": "B", "reason": "r"}, {"op": "RETIRE", "id": 999999, "reason": "r"}])
    with pytest.raises(ValueError):
        memory.remember(user, "s1", "user", "B y olvida 999999")
    assert rows(user) == before


def test_recall_ejemplo_del_plan(user, monkeypatch):
    fake_llm(monkeypatch, [{"op": "ADD", "text": "El usuario vive en Bogotá", "reason": "r"}])
    memory.remember(user, "s1", "user", "Vivo en Bogotá")
    fake_llm(monkeypatch, [{"op": "ADD", "text": "El presupuesto del proyecto Andina es de 10 millones",
                            "reason": "r"}])
    memory.remember(user, "s1", "user", "El presupuesto de Andina es de 10 millones")
    bogota = rows(user)[0][0]["id"]
    fake_llm(monkeypatch, [{"op": "REPLACE", "id": bogota, "text": "El usuario vive en Cartagena", "reason": "r"}])
    memory.remember(user, "s2", "user", "Me mudé a Cartagena")

    hoy = memory.datetime.now(memory.TZ).date().isoformat()
    assert memory.recall(user) == (
        "VIGENTE:\n"
        f"- El presupuesto del proyecto Andina es de 10 millones (desde {hoy})\n"
        f"- El usuario vive en Cartagena (desde {hoy})\n"
        "HISTORIAL (ya no es cierto):\n"
        f"- El usuario vive en Bogotá ({hoy} a {hoy})"
    )
    assert memory.recall(user + "-otro") == ""


def test_recall_limita_y_prioriza_la_consulta(user):
    with db.connection() as conn:
        msg = conn.execute("INSERT INTO messages (user_id, session_id, role, content) VALUES (%s, 's', 'user', 'x') "
                           "RETURNING id", (user,)).fetchone()["id"]
        texts = [f"El usuario tiene la nota número {i} sobre asuntos varios" for i in range(400)]
        texts.insert(3, "El usuario es alérgico al maní")
        for t in texts:
            conn.execute("INSERT INTO memories (user_id, text, reason, source_message_id) VALUES (%s, %s, 'r', %s)",
                         (user, t, msg))
    ctx = memory.recall(user, "¿Qué alergias tengo? soy alérgica")
    assert len(ctx) <= memory.MAX_CHARS + 50
    assert "alérgico al maní" in ctx


def test_respuesta_del_agente_no_se_reconcilia(user, monkeypatch):
    monkeypatch.setattr(memory, "llm", lambda *a, **k: pytest.fail("no debe llamar al modelo"))
    assert memory.remember(user, "s1", "assistant", "Vives en Cartagena") == []
    assert rows(user) == ([], 1)
