"""Fachada HTTP (contrato de la API, docs/001-spring-zero-mvp-tasks.md)."""

import logging
from datetime import datetime
from typing import Annotated, Any

from fastapi import APIRouter, HTTPException, Query, Response, status
from fastapi.concurrency import run_in_threadpool
from pydantic import BaseModel, Field

from app import core, db

log = logging.getLogger(__name__)
router = APIRouter()

# Identificador elegido por el usuario (RF-8.2): letras (con tildes), números, espacio, . _ @ -
ID_PATTERN = r"^[\w.@-](?:[\w .@-]{0,62}[\w.@-])?$"
UserId = Annotated[str, Field(min_length=1, max_length=64, pattern=ID_PATTERN)]
Text = Annotated[str, Field(min_length=1, max_length=4000)]
UserIdQuery = Annotated[str, Query(min_length=1, max_length=64, pattern=ID_PATTERN)]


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
    try:
        await run_in_threadpool(db.reset_user, user_id)
    except Exception:
        log.exception("reset_user falló")
        raise _unavailable("reiniciar la memoria") from None
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/remember", response_model=RememberOut)
async def remember(body: RememberIn) -> RememberOut:
    try:
        ops = await run_in_threadpool(core.remember, body.user_id, "api", body.text)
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
