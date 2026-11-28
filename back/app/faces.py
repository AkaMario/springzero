"""Rostros: reconocer y recordar personas (solo personas).

Flujo
- Registrar (`POST /faces`): la foto debe contener exactamente una cara. Se guarda
  en MinIO (recodificada a JPEG, sin EXIF ni GPS) y su embedding va a la tabla
  Iceberg `iceberg.springzero.faces`, que vive en MinIO y se consulta con Trino.
- Reconocer (`POST /faces/recognize`): por cada cara detectada, Trino calcula la
  similitud coseno contra las caras registradas POR ESE USUARIO. La foto no se guarda.
- Si no hay ninguna cara, se rechaza y no se guarda nada.

Privacidad
- Solo se compara dentro del mismo usuario (RF-8.1); nunca entre usuarios.
- El reinicio de memoria borra fotos y filas, y expira los snapshots de Iceberg
  para que los datos no sobrevivan en versiones anteriores (RF-11.2).

Modelos locales de OpenCV Zoo (funcionan sin internet, RNF-8):
YuNet (detección, MIT) y SFace (reconocimiento, Apache-2.0).
"""

import hashlib
import io
import logging
import os
import threading
import uuid
from dataclasses import dataclass
from pathlib import Path
from typing import Any

os.environ.setdefault("OPENCV_IO_MAX_IMAGE_PIXELS", str(40_000_000))  # evita bombas de descompresión

import cv2
import numpy as np
from minio import Minio
from minio.deleteobjects import DeleteObject

from app import analytics
from app.config import get_settings

log = logging.getLogger(__name__)

DETECTOR_FILE = "face_detection_yunet_2023mar.onnx"
RECOGNIZER_FILE = "face_recognition_sface_2021dec.onnx"
MAX_SIDE = 1280
MAX_FACES = 10
TABLE = "iceberg.springzero.faces"


class NoPerson(ValueError):
    """La imagen no contiene ninguna cara."""


class InvalidImage(ValueError):
    """El archivo no es una imagen válida."""


class TooManyPeople(ValueError):
    """Para registrar hace falta una sola cara."""


@dataclass(frozen=True)
class Face:
    bbox: list[int]  # x, y, ancho, alto
    score: float
    embedding: list[float]  # 128 valores, norma 1


# ---------- Visión (OpenCV) ----------

_vision_lock = threading.Lock()  # los modelos de OpenCV no son seguros entre hilos
_detector: Any = None
_recognizer: Any = None


def _models() -> tuple[Any, Any]:
    global _detector, _recognizer
    if _detector is None:
        s = get_settings()
        base = Path(s.face_models_dir)
        _detector = cv2.FaceDetectorYN.create(str(base / DETECTOR_FILE), "", (320, 320), s.face_min_score)
        _recognizer = cv2.FaceRecognizerSF.create(str(base / RECOGNIZER_FILE), "")
    return _detector, _recognizer


def decode(data: bytes) -> np.ndarray:
    image = cv2.imdecode(np.frombuffer(data, np.uint8), cv2.IMREAD_COLOR)
    if image is None:
        raise InvalidImage("El archivo no es una imagen válida.")
    h, w = image.shape[:2]
    scale = MAX_SIDE / max(h, w)
    if scale < 1:
        image = cv2.resize(image, (int(w * scale), int(h * scale)), interpolation=cv2.INTER_AREA)
    return image


def detect(image: np.ndarray) -> list[Face]:
    """Caras con su embedding. Lista vacía si no hay personas."""
    h, w = image.shape[:2]
    with _vision_lock:
        detector, recognizer = _models()
        detector.setInputSize((w, h))
        _, found = detector.detect(image)
        if found is None:
            return []
        faces = []
        for row in found[:MAX_FACES]:
            aligned = recognizer.alignCrop(image, row)
            vec = recognizer.feature(aligned).flatten().astype(np.float64)
            vec /= np.linalg.norm(vec) or 1.0
            faces.append(Face([int(v) for v in row[:4]], float(row[14]), vec.tolist()))
    return faces


def to_jpeg(image: np.ndarray) -> bytes:
    ok, buf = cv2.imencode(".jpg", image, [cv2.IMWRITE_JPEG_QUALITY, 90])
    if not ok:
        raise InvalidImage("No se pudo procesar la imagen.")
    return buf.tobytes()


# ---------- Almacenamiento: MinIO (fotos) ----------

_minio: Minio | None = None


def _storage() -> Minio:
    global _minio
    if _minio is None:
        s = get_settings()
        _minio = Minio(
            s.minio_endpoint,
            access_key=s.minio_access_key,
            secret_key=s.minio_secret_key.get_secret_value(),
            secure=s.minio_secure,
        )
    return _minio


def _prefix(user_id: str) -> str:
    # Las rutas no exponen el identificador del usuario.
    return f"faces/{hashlib.sha256(user_id.encode()).hexdigest()[:32]}/"


# ---------- Metadatos: Iceberg vía Trino ----------

_DDL = (
    "CREATE SCHEMA IF NOT EXISTS iceberg.springzero",
    f"""CREATE TABLE IF NOT EXISTS {TABLE} (
          face_id varchar, user_id varchar, name varchar, object_key varchar,
          embedding array(double), bbox array(integer),
          created_at timestamp(6) with time zone
        ) WITH (format = 'PARQUET', partitioning = ARRAY['user_id'])""",
)
# Partición por usuario: borrar a un usuario elimina archivos completos, sin
# dejar sus datos dentro de archivos compartidos con otros.
_table_ready = False
_table_lock = threading.Lock()


def _ensure_table() -> None:
    global _table_ready
    if _table_ready:
        return
    with _table_lock:
        if not _table_ready:
            for ddl in _DDL:
                analytics.query(ddl)
            _table_ready = True


_SCORE = "reduce(zip_with(embedding, ?, (a, b) -> a * b), 0.0E0, (s, x) -> s + x, s -> s)"


def _best_match(user_id: str, embedding: list[float]) -> dict[str, Any] | None:
    rows = analytics.query(
        f"SELECT face_id, name, {_SCORE} AS score FROM {TABLE} WHERE user_id = ? ORDER BY score DESC LIMIT 1",
        [embedding, user_id],
    )
    return rows[0] if rows else None


# ---------- Casos de uso ----------

def enroll(user_id: str, name: str, data: bytes) -> dict[str, Any]:
    image = decode(data)
    faces = detect(image)
    if not faces:
        raise NoPerson("La imagen no contiene una persona; no se guardó.")
    if len(faces) > 1:
        raise TooManyPeople(f"Hay {len(faces)} personas; usa una foto con una sola cara para registrarla.")
    _ensure_table()
    face = faces[0]
    face_id = uuid.uuid4().hex
    key = f"{_prefix(user_id)}{face_id}.jpg"
    jpeg = to_jpeg(image)
    s = get_settings()
    _storage().put_object(s.minio_bucket, key, io.BytesIO(jpeg), len(jpeg), content_type="image/jpeg")
    try:
        analytics.query(
            f"INSERT INTO {TABLE} VALUES (?, ?, ?, ?, ?, ?, current_timestamp)",
            [face_id, user_id, name, key, face.embedding, face.bbox],
        )
    except Exception:
        _storage().remove_object(s.minio_bucket, key)  # sin metadatos no se deja la foto huérfana
        raise
    return {"face_id": face_id, "name": name, "bbox": face.bbox}


def recognize(user_id: str, data: bytes) -> list[dict[str, Any]]:
    faces = detect(decode(data))
    if not faces:
        raise NoPerson("La imagen no contiene una persona.")
    _ensure_table()
    threshold = get_settings().face_match_threshold
    people = []
    for face in faces:
        match = _best_match(user_id, face.embedding)
        known = match is not None and match["score"] >= threshold
        people.append({
            "bbox": face.bbox,
            "name": match["name"] if known else None,
            "face_id": match["face_id"] if known else None,
            "similarity": round(match["score"], 3) if match else None,
        })
    return people


def list_faces(user_id: str) -> list[dict[str, Any]]:
    _ensure_table()
    return analytics.query(
        f"SELECT face_id, name, created_at FROM {TABLE} WHERE user_id = ? ORDER BY created_at DESC",
        [user_id],
    )


def image(user_id: str, face_id: str) -> bytes | None:
    _ensure_table()
    rows = analytics.query(
        f"SELECT object_key FROM {TABLE} WHERE user_id = ? AND face_id = ?", [user_id, face_id]
    )
    if not rows:
        return None
    resp = _storage().get_object(get_settings().minio_bucket, rows[0]["object_key"])
    try:
        return resp.read()
    finally:
        resp.close()
        resp.release_conn()


def purge_user(user_id: str) -> None:
    """Borra definitivamente fotos y metadatos de un usuario (parte del reinicio, RF-11.2)."""
    s = get_settings()
    storage = _storage()
    objects = [DeleteObject(o.object_name) for o in storage.list_objects(
        s.minio_bucket, prefix=_prefix(user_id), recursive=True)]
    errors = list(storage.remove_objects(s.minio_bucket, objects)) if objects else []
    if errors:
        raise RuntimeError(f"MinIO no borró {len(errors)} objetos")
    _ensure_table()
    analytics.query(f"DELETE FROM {TABLE} WHERE user_id = ?", [user_id])
    # Sin esto, los snapshots anteriores de Iceberg conservarían los embeddings.
    analytics.query(f"ALTER TABLE {TABLE} EXECUTE expire_snapshots(retention_threshold => '0s')")
    analytics.query(f"ALTER TABLE {TABLE} EXECUTE remove_orphan_files(retention_threshold => '0s')")
