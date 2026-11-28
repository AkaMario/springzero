"""Rostros con los modelos reales; Trino y MinIO se simulan en memoria.

Requiere los modelos y las fotos de muestra de OpenCV en back/models
(scripts/fetch_face_models.sh y models/_samples/). Si faltan, se omite.
"""

from pathlib import Path

import cv2
import numpy as np
import pytest
from fastapi.testclient import TestClient

from app.config import get_settings

MODELS = Path(__file__).resolve().parents[1] / "models"
SAMPLES = MODELS / "_samples"
pytestmark = pytest.mark.skipif(
    not (MODELS / "face_recognition_sface_2021dec.onnx").exists() or not (SAMPLES / "lena.jpg").exists(),
    reason="Faltan los modelos o las fotos de muestra",
)


class FakeLake:
    """Imita las consultas que `faces` hace a Trino."""

    def __init__(self):
        self.rows = []
        self.sql = []

    def query(self, sql, params=None):
        self.sql.append(sql)
        head = " ".join(sql.split())[:40]
        if head.startswith("INSERT"):
            keys = ("face_id", "user_id", "name", "object_key", "embedding", "bbox")
            self.rows.append(dict(zip(keys, params, strict=True)))
        elif "AS score" in sql:
            emb, user = params
            cands = [
                {"face_id": r["face_id"], "name": r["name"], "score": float(np.dot(emb, r["embedding"]))}
                for r in self.rows
                if r["user_id"] == user
            ]
            return sorted(cands, key=lambda r: -r["score"])[:1]
        elif head.startswith("DELETE"):
            self.rows = [r for r in self.rows if r["user_id"] != params[0]]
        return []


class FakeStorage:
    def __init__(self):
        self.objects = {}

    def put_object(self, bucket, key, data, length, content_type):
        self.objects[key] = data.read()

    def remove_object(self, bucket, key):
        self.objects.pop(key, None)


@pytest.fixture
def env(monkeypatch):
    monkeypatch.setenv("FACES_ENABLED", "true")
    get_settings.cache_clear()
    from app import faces
    from app.main import app

    lake, storage = FakeLake(), FakeStorage()
    monkeypatch.setattr(faces.analytics, "query", lake.query)
    monkeypatch.setattr(faces, "_storage", lambda: storage)
    monkeypatch.setattr(faces, "_table_ready", True)
    yield TestClient(app), lake, storage
    get_settings.cache_clear()


def photo(name):
    return (SAMPLES / name).read_bytes()


def upload(client, path, user, data, name=None, ctype="image/jpeg"):
    form = {"user_id": user} | ({"name": name} if name else {})
    return client.post(path, data=form, files={"image": ("foto.jpg", data, ctype)})


def test_sin_persona_no_guarda_nada(env):
    client, lake, storage = env
    r = upload(client, "/faces", "ana", photo("baboon.jpg"), name="Mono")
    assert r.status_code == 422
    assert "no contiene una persona" in r.json()["detail"]
    assert storage.objects == {} and lake.rows == []


def test_registrar_y_reconocer_solo_dentro_del_mismo_usuario(env):
    client, _, storage = env
    r = upload(client, "/faces", "ana", photo("lena.jpg"), name="Lena")
    assert r.status_code == 201, r.text
    assert len(storage.objects) == 1
    key = next(iter(storage.objects))
    assert key.startswith("faces/") and "ana" not in key  # la ruta no expone el usuario
    assert storage.objects[key][:2] == b"\xff\xd8"  # JPEG recodificado

    espejo = cv2.imencode(".jpg", cv2.flip(cv2.imread(str(SAMPLES / "lena.jpg")), 1))[1].tobytes()
    seen = upload(client, "/faces/recognize", "ana", espejo).json()["people"]
    assert [p["name"] for p in seen] == ["Lena"]

    otro = upload(client, "/faces/recognize", "luis", espejo).json()["people"]
    assert [p["name"] for p in otro] == [None]  # otro usuario no reconoce caras ajenas

    desconocida = upload(client, "/faces/recognize", "ana", photo("messi5.jpg")).json()["people"]
    assert [p["name"] for p in desconocida] == [None]
    assert len(storage.objects) == 1  # reconocer no guarda fotos


def test_registrar_exige_una_sola_cara(env):
    client, _, storage = env
    a = cv2.imread(str(SAMPLES / "lena.jpg"))
    b = cv2.resize(cv2.imread(str(SAMPLES / "messi5.jpg")), (a.shape[1], a.shape[0]))
    dos = cv2.imencode(".jpg", np.hstack([a, b]))[1].tobytes()
    r = upload(client, "/faces", "ana", dos, name="Grupo")
    assert r.status_code == 422 and "2 personas" in r.json()["detail"]
    assert storage.objects == {}


def test_rechaza_archivos_que_no_son_imagen(env):
    client, _, _ = env
    assert upload(client, "/faces", "ana", b"%PDF-1.7", name="X", ctype="application/pdf").status_code == 415
    assert upload(client, "/faces", "ana", b"no soy una imagen", name="X").status_code == 422


def test_nombre_invalido(env):
    client, _, _ = env
    assert upload(client, "/faces", "ana", photo("lena.jpg"), name="<script>").status_code == 422


def test_reinicio_borra_rostros_antes_que_la_memoria(env, monkeypatch):
    client, _, _ = env
    from app import db, faces

    calls = []
    monkeypatch.setattr(faces, "purge_user", lambda u: calls.append(("faces", u)))
    monkeypatch.setattr(db, "reset_user", lambda u: calls.append(("db", u)))
    assert client.delete("/memories", params={"user_id": "ana"}).status_code == 204
    assert calls == [("faces", "ana"), ("db", "ana")]


def test_desactivado(monkeypatch):
    monkeypatch.setenv("FACES_ENABLED", "false")
    get_settings.cache_clear()
    from app.main import app

    r = TestClient(app).post("/faces/recognize", data={"user_id": "ana"}, files={"image": ("a.jpg", b"x")})
    assert r.status_code == 404


# ---------- Fotos dentro del chat ----------

@pytest.mark.parametrize(
    ("message", "intent", "name", "is_self"),
    [
        ("Mucho gusto, soy mario", "register", "Mario", True),
        ("me llamo Ana María", "register", "Ana María", True),
        ("Esta es mi hermana Lucía", "register", "Lucía", False),
        ("¿Quién soy?", "identify", None, True),
        ("¿quién es?", "identify", None, False),
        ("", "identify", None, False),
    ],
)
def test_intencion_de_la_foto_sin_modelo(message, intent, name, is_self):
    from app import photo_chat

    got = photo_chat._intent_fallback(message) if message else photo_chat.parse_intent(message)
    assert (got["intent"], got["name"]) == (intent, name)
    if message:
        assert got["self"] is is_self


@pytest.fixture
def chat_env(env, monkeypatch):
    from app import core

    monkeypatch.setattr(core, "_memory", lambda: None)  # sin modelo: reglas de respaldo
    said = []
    monkeypatch.setattr(core, "chat", lambda u, s, m, mem: said.append(m) or f"¡Mucho gusto! ({m})")
    return (*env, said)


def chat_photo(client, user, data, message):
    return client.post(
        "/chat/photo",
        data={"user_id": user, "session_id": "s1", "message": message, "memory": "true"},
        files={"image": ("foto.jpg", data, "image/jpeg")},
    )


def test_chat_registra_con_soy_y_reconoce_con_quien_soy(chat_env):
    client, _, storage, said = chat_env
    r = chat_photo(client, "mario", photo("lena.jpg"), "Mucho gusto, soy Mario")
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["action"] == "registered"
    assert "Guardé tu cara" in body["reply"] and "¡Mucho gusto!" in body["reply"]
    assert said == ["Mucho gusto, soy Mario"]  # el agente recibe el mensaje para recordarlo
    assert len(storage.objects) == 1

    espejo = cv2.imencode(".jpg", cv2.flip(cv2.imread(str(SAMPLES / "lena.jpg")), 1))[1].tobytes()
    r = chat_photo(client, "mario", espejo, "¿Quién soy?")
    assert r.json()["action"] == "recognized"
    assert r.json()["reply"].startswith("Eres **Mario**")
    assert len(storage.objects) == 1  # reconocer no guarda


def test_chat_foto_desconocida_y_sin_persona(chat_env):
    client, _, storage, _ = chat_env
    r = chat_photo(client, "mario", photo("messi5.jpg"), "")
    assert r.json()["action"] == "recognized"
    assert "No reconozco a esta persona" in r.json()["reply"]
    r = chat_photo(client, "mario", photo("baboon.jpg"), "Esta es mi mascota Coco")
    assert r.json()["action"] == "no_person"
    assert storage.objects == {}


def test_chat_sin_memoria_no_usa_fotos(chat_env):
    client, _, storage, _ = chat_env
    r = client.post(
        "/chat/photo",
        data={"user_id": "mario", "session_id": "s1", "message": "soy Mario", "memory": "false"},
        files={"image": ("foto.jpg", photo("lena.jpg"), "image/jpeg")},
    )
    assert r.json()["action"] == "none"
    assert storage.objects == {}
