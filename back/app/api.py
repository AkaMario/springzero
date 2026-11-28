"""Fachada HTTP (contrato de la API, docs/001-spring-zero-mvp-tasks.md)."""

import logging
from datetime import datetime
from typing import Annotated, Any

from fastapi import APIRouter, File, Form, HTTPException, Query, Response, UploadFile, status
from fastapi import Path as PathParam
from fastapi.concurrency import run_in_threadpool
from pydantic import BaseModel, Field

from app import core, db
from app.config import get_settings

log = logging.getLogger(__name__)
router = APIRouter()

# Identificador elegido por el usuario (RF-8.2): letras (con tildes), números, espacio, . _ @ -
ID_PATTERN = r"^[\w.@-](?:[\w .@-]{0,62}[\w.@-])?$"
UserId = Annotated[str, Field(min_length=1, max_length=64, pattern=ID_PATTERN)]
Text = Annotated[str, Field(min_length=1, max_length=4000)]
UserIdQuery = Annotated[str, Query(min_length=1, max_length=64, pattern=ID_PATTERN)]
UserIdForm = Annotated[str, Form(min_length=1, max_length=64, pattern=ID_PATTERN)]
# Nombre de una persona: letras (con tildes), espacios, apóstrofo, punto y guion
PersonName = Annotated[str, Form(min_length=1, max_length=80, pattern=r"^[^\W\d_](?:[\w '.-]{0,78}[\w.])?$")]


# ---------- Modelos ----------

class ChatIn(BaseModel):
    user_id: UserId
    session_id: UserId
    message: Text
    memory: bool = True


class ChatOut(BaseModel):
    reply: str


class RememberIn(BaseModel):
    user_id: UserId
    text: Text


class RememberOut(BaseModel):
    ops: list[dict[str, Any]]


class RecallIn(BaseModel):
    user_id: UserId
    query: Annotated[str, Field(max_length=4000)] = ""


class RecallOut(BaseModel):
    context: str


class MessageRef(BaseModel):
    content: str
    created_at: datetime


class Memory(BaseModel):
    id: int
    text: str
    reason: str
    valid_from: datetime
    valid_to: datetime | None
    close_reason: str | None
    superseded_by: int | None
    source: MessageRef
    closed_by: MessageRef | None


# ---------- Endpoints ----------

def _unavailable(action: str) -> HTTPException:
    return HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, f"La memoria no está disponible: no se pudo {action}.")


@router.post("/chat", response_model=ChatOut)
async def chat(body: ChatIn) -> ChatOut:
    # Los fallos de memoria (RF-13) los resuelve el agente dentro de `reply`.
    try:
        reply = await run_in_threadpool(core.chat, body.user_id, body.session_id, body.message, body.memory)
    except Exception:
        log.exception("chat falló")
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "El agente no está disponible.") from None
    return ChatOut(reply=reply)


@router.get("/memories", response_model=list[Memory])
async def list_memories(user_id: UserIdQuery) -> list[dict[str, Any]]:
    try:
        return await run_in_threadpool(db.list_memories, user_id)
    except Exception:
        log.exception("list_memories falló")
        raise _unavailable("leer los recuerdos") from None


@router.delete("/memories", status_code=status.HTTP_204_NO_CONTENT)
async def reset_memories(user_id: UserIdQuery) -> Response:
    # La confirmación la pide el panel (RF-11.1); aquí se ejecuta.
    # Primero rostros (MinIO + Iceberg) y después Postgres: si algo falla, el
    # reinicio se puede repetir sin dejar fotos de un usuario "ya reiniciado".
    try:
        if get_settings().faces_enabled:
            from app import faces

            await run_in_threadpool(faces.purge_user, user_id)
        await run_in_threadpool(db.reset_user, user_id)
    except Exception:
        log.exception("reset_user falló")
        raise _unavailable("reiniciar la memoria") from None
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/remember", response_model=RememberOut)
async def remember(body: RememberIn) -> RememberOut:
    try:
        ops = await run_in_threadpool(core.remember, body.user_id, "api", body.text)
    except core.CoreUnavailable:
        raise _unavailable("guardar el mensaje (el núcleo de memoria aún no está conectado)") from None
    except Exception:
        log.exception("remember falló")
        raise _unavailable("guardar el mensaje") from None
    return RememberOut(ops=ops)


@router.post("/recall", response_model=RecallOut)
async def recall(body: RecallIn) -> RecallOut:
    try:
        context = await run_in_threadpool(core.recall, body.user_id, body.query)
    except Exception:
        log.exception("recall falló")
        raise _unavailable("recuperar los recuerdos") from None
    return RecallOut(context=context)


# ---------- Rostros (solo personas) ----------

class FaceOut(BaseModel):
    face_id: str
    name: str
    bbox: list[int]


class FaceSummary(BaseModel):
    face_id: str
    name: str
    created_at: datetime


class RecognizedPerson(BaseModel):
    bbox: list[int]
    name: str | None  # None = persona desconocida para este usuario
    face_id: str | None
    similarity: float | None


class RecognizeOut(BaseModel):
    people: list[RecognizedPerson]


ALLOWED_IMAGE_TYPES = {"image/jpeg", "image/png", "image/webp"}


def _faces():
    if not get_settings().faces_enabled:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "El reconocimiento de rostros no está activado.")
    from app import faces

    return faces


async def _read_image(image: UploadFile) -> bytes:
    if image.content_type not in ALLOWED_IMAGE_TYPES:
        raise HTTPException(status.HTTP_415_UNSUPPORTED_MEDIA_TYPE, "Usa una imagen JPEG, PNG o WebP.")
    limit = get_settings().face_max_upload_bytes
    data = await image.read(limit + 1)
    if len(data) > limit:
        raise HTTPException(status.HTTP_413_CONTENT_TOO_LARGE, f"La imagen supera {limit // 1024 // 1024} MB.")
    return data


async def _run_faces(fn, *args):
    faces = _faces()
    try:
        return await run_in_threadpool(fn, *args)
    except (faces.NoPerson, faces.TooManyPeople, faces.InvalidImage) as exc:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, str(exc)) from None
    except HTTPException:
        raise
    except Exception:
        log.exception("rostros: fallo de almacenamiento")
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "El almacén de rostros no está disponible.") from None


@router.post("/faces", response_model=FaceOut, status_code=status.HTTP_201_CREATED, tags=["faces"])
async def enroll_face(user_id: UserIdForm, name: PersonName, image: Annotated[UploadFile, File()]) -> dict:
    """Recuerda a una persona: la foto debe tener una sola cara. Sin cara, no se guarda nada."""
    faces = _faces()
    return await _run_faces(faces.enroll, user_id, name.strip(), await _read_image(image))


@router.post("/faces/recognize", response_model=RecognizeOut, tags=["faces"])
async def recognize_faces(user_id: UserIdForm, image: Annotated[UploadFile, File()]) -> dict:
    """Reconoce a las personas de la foto entre las que registró este usuario. La foto no se guarda."""
    faces = _faces()
    return {"people": await _run_faces(faces.recognize, user_id, await _read_image(image))}


@router.get("/faces", response_model=list[FaceSummary], tags=["faces"])
async def list_faces(user_id: UserIdQuery) -> list[dict]:
    faces = _faces()
    return await _run_faces(faces.list_faces, user_id)


@router.get("/faces/{face_id}/image", tags=["faces"], response_class=Response)
async def face_image(
    face_id: Annotated[str, PathParam(pattern=r"^[0-9a-f]{32}$")], user_id: UserIdQuery
) -> Response:
    """Foto de registro; solo la recibe el usuario que la subió."""
    faces = _faces()
    data = await _run_faces(faces.image, user_id, face_id)
    if data is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND)
    return Response(data, media_type="image/jpeg", headers={"Cache-Control": "private, no-store"})


# ---------- Fotos dentro del chat ----------

class PhotoChatOut(BaseModel):
    reply: str
    action: str  # registered | recognized | no_person | too_many | none | error
    people: list[RecognizedPerson] = []


@router.post("/chat/photo", response_model=PhotoChatOut, tags=["faces"])
async def chat_photo(
    user_id: UserIdForm,
    session_id: UserIdForm,
    image: Annotated[UploadFile, File()],
    message: Annotated[str, Form(max_length=4000)] = "",
    memory: Annotated[bool, Form()] = True,
) -> dict:
    """Un turno de chat con foto: «soy Mario» la registra; «¿quién soy?» la reconoce."""
    faces = _faces()
    from app import photo_chat

    data = await _read_image(image)
    try:
        return await run_in_threadpool(photo_chat.handle, user_id, session_id, message.strip(), data, memory)
    except faces.InvalidImage as exc:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, str(exc)) from None
