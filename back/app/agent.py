"""T-23 · Un turno de chat: recall → respuesta → remember."""

import logging
from datetime import datetime

from app import memory

log = logging.getLogger(__name__)

WITH_MEMORY = """Eres el asistente de SpringZero y conversas en español. Fecha de hoy: {today}.
Abajo está la MEMORIA del usuario: lo que te contó en conversaciones anteriores.

- Los datos sobre el usuario, otras personas, su trabajo, proyectos o cualquier tema salen solo de la sección VIGENTE. Combínalos y razona con ellos: sugerir, recomendar o calcular a partir de la MEMORIA está bien.
- Usa el HISTORIAL solo si el usuario pregunta por el pasado (antes, inicial, anterior) y aclara que eso ya no está vigente.
- Si la respuesta depende de un dato que no está en la MEMORIA ni en el mensaje, di que no lo sabes porque no te lo ha contado. Nunca inventes datos.
- Si cuenta algo nuevo, un cambio o que algo ya no es así, reconócelo con naturalidad: la memoria se actualiza sola.
- Si pide olvidar algo concreto, confirma que lo olvidarás; si no está en la MEMORIA, dile que no lo tenías registrado.
- Solo si pide borrar, olvidar o cambiar toda su memoria o un bloque de recuerdos, explica que eso se hace con el botón de reinicio del panel de memoria.
- Responde breve.

MEMORIA:
{context}"""

WITHOUT_MEMORY = """Eres un asistente conversacional en español. No tienes memoria de conversaciones anteriores \
ni datos del usuario: si la respuesta depende de algo que no está en el mensaje, di que no lo sabes. Responde breve."""

RECALL_FAILED = "⚠️ En este momento no puedo acceder a tu memoria; respondí sin ella."
SAVE_FAILED = "⚠️ Este mensaje no quedó guardado en tu memoria."
REPLY_FAILED = "No pude generar una respuesta en este momento."


def chat(user_id: str, session_id: str, message: str, use_memory: bool = True) -> str:
    """Los avisos de fallo van dentro del texto (RF-13.1, RF-13.2); no hay reintentos (RF-13.4)."""
    if not use_memory:  # RF-12.2: ni lee ni escribe recuerdos
        try:
            return memory.llm(WITHOUT_MEMORY, message)
        except Exception:
            log.exception("chat sin memoria")
            return REPLY_FAILED

    notes = []
    try:
        context = memory.recall(user_id, message) or "(vacía)"
    except Exception:
        log.exception("recall")
        context, notes = "(no disponible)", [RECALL_FAILED]

    try:
        today = datetime.now(memory.TZ).date().isoformat()
        reply = memory.llm(WITH_MEMORY.format(today=today, context=context), message)
    except Exception:
        log.exception("respuesta")
        reply = REPLY_FAILED

    try:
        memory.remember(user_id, session_id, "user", message)
        memory.remember(user_id, session_id, "assistant", reply)
    except Exception:
        log.exception("remember")
        notes.append(SAVE_FAILED)

    return "\n\n".join([reply, *notes])
