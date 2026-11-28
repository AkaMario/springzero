"""Fotos dentro del chat: registrar o reconocer personas según lo que diga el mensaje.

- "Mucho gusto, soy Mario" + foto      → registra la cara como Mario y el agente responde.
- "Esta es mi hermana Ana" + foto      → registra a Ana.
- "¿Quién soy?" / "¿quién es?" / nada  → reconoce a las personas de la foto.
- Foto sin personas                    → lo dice y no guarda nada.

Los fallos se avisan dentro de la respuesta, como el resto del chat (RF-13).
"""

import json
import logging
import re
from typing import Any

from app import core, faces

log = logging.getLogger(__name__)

NAME_RE = re.compile(r"^[^\W\d_](?:[\w '.-]{0,78}[\w.])?$")

_INTENT_PROMPT = """Analiza el mensaje que un usuario envía junto con una foto. Devuelve SOLO este JSON:
{"intent": "register" | "identify", "name": string | null, "self": boolean}

- register: el mensaje dice quién es la persona de la foto o pide recordarla con un nombre
  ("soy Mario", "me llamo Ana", "esta es mi hermana Lucía", "él es Juan, guárdalo").
- identify: pregunta quién es o si la reconoces ("¿quién soy?", "¿quién es?", "¿me reconoces?"),
  o no da ningún nombre.
- name: solo el nombre propio de la persona de la foto, como lo escribió el usuario. null si no hay.
- self: true si la persona de la foto es el propio usuario ("soy", "me llamo", "¿quién soy?")."""

# Respaldo sin modelo: frases típicas en español.
_SELF_NAME = re.compile(r"\b(?:soy|me llamo|mi nombre es)\s+([^\W\d_][\w'-]*(?:\s+[A-ZÁÉÍÓÚÑ][\w'-]*)?)", re.IGNORECASE)
_OTHER_NAME = re.compile(
    r"\b(?:es|se llama|ella es|él es|el es|esta es|este es)\s+(?:mi\s+\w+\s+|el\s+|la\s+)?"
    r"([A-ZÁÉÍÓÚÑ][\w'-]*(?:\s+[A-ZÁÉÍÓÚÑ][\w'-]*)?)"
)
_QUESTION = re.compile(r"\bqui[eé]n\b|reconoc|\?\s*$", re.IGNORECASE)


def _clean_name(value: Any) -> str | None:
    if not isinstance(value, str):
        return None
    name = " ".join(value.strip().strip(".,;:!¡¿?\"'").split())
    if not name or not NAME_RE.match(name):
        return None
    return " ".join(part[:1].upper() + part[1:] for part in name.split(" "))


def _intent_fallback(message: str) -> dict[str, Any]:
    if not message.strip() or _QUESTION.search(message):
        return {"intent": "identify", "name": None, "self": bool(re.search(r"\bsoy\b|\bme\b", message, re.IGNORECASE))}
    if m := _SELF_NAME.search(message):
        return {"intent": "register", "name": _clean_name(m.group(1)), "self": True}
    if m := _OTHER_NAME.search(message):
        return {"intent": "register", "name": _clean_name(m.group(1)), "self": False}
    return {"intent": "identify", "name": None, "self": False}


def parse_intent(message: str) -> dict[str, Any]:
    """Qué quiere hacer el usuario con la foto. Usa el modelo si está; si no, reglas simples."""
    if not message.strip():
        return {"intent": "identify", "name": None, "self": False}
    llm = getattr(core._memory(), "llm", None)
    if llm is not None:
        try:
            data = json.loads(llm(_INTENT_PROMPT, message, json_out=True))
            intent = data.get("intent") if data.get("intent") in ("register", "identify") else "identify"
            name = _clean_name(data.get("name"))
            if intent == "register" and name is None:
                intent = "identify"
            return {"intent": intent, "name": name, "self": bool(data.get("self"))}
        except Exception as exc:  # noqa: BLE001 - el respaldo cubre fallos del modelo
            log.warning("intención de la foto: respaldo por %s", type(exc).__name__)
    return _intent_fallback(message)


def _join(names: list[str]) -> str:
    return names[0] if len(names) == 1 else ", ".join(names[:-1]) + " y " + names[-1]


def _describe(people: list[dict[str, Any]], self_question: bool) -> str:
    known = [p for p in people if p["name"]]
    unknown = len(people) - len(known)
    if len(people) == 1:
        p = people[0]
        if p["name"]:
            pct = f" (coincidencia del {round(p['similarity'] * 100)} %)" if p["similarity"] is not None else ""
            return (f"Eres **{p['name']}**{pct}." if self_question else f"Es **{p['name']}**{pct}.")
        return (
            "No reconozco a esta persona. Si me dices quién es —por ejemplo, «es mi hermana Ana» "
            "o «soy Mario»— la recordaré para la próxima vez."
        )
    parts = [f"**{p['name']}**" for p in known]
    if unknown:
        parts.append(f"{unknown} {'persona' if unknown == 1 else 'personas'} que no conozco")
    return f"Veo a {len(people)} personas: {_join(parts)}."


def handle(user_id: str, session_id: str, message: str, image: bytes, use_memory: bool) -> dict[str, Any]:
    if not use_memory:
        return {"reply": "Este chat no tiene memoria: no puedo guardar ni reconocer personas.", "action": "none"}

    intent = parse_intent(message)
    try:
        if intent["intent"] == "register":
            face = faces.enroll(user_id, intent["name"], image)
            reply = ""
            try:  # el agente responde y guarda lo dicho (p. ej., "El usuario se llama Mario")
                reply = core.chat(user_id, session_id, message, True)
            except Exception:
                log.exception("chat tras registrar foto")
            who = "tu cara" if intent["self"] else f"la cara de **{intent['name']}**"
            confirm = f"📷 Guardé {who}. La próxima vez que me envíes una foto, la reconoceré."
            return {
                "reply": f"{reply}\n\n{confirm}" if reply else confirm,
                "action": "registered",
                "people": [{"bbox": face["bbox"], "name": face["name"], "face_id": face["face_id"],
                            "similarity": None}],
            }
        people = faces.recognize(user_id, image)
        return {"reply": _describe(people, intent["self"]), "action": "recognized", "people": people}
    except faces.NoPerson:
        return {"reply": "En la foto no veo a ninguna persona, así que no guardé nada.", "action": "no_person"}
    except faces.TooManyPeople as exc:
        return {
            "reply": f"{exc} Envíame una foto donde aparezca solo esa persona para recordarla.",
            "action": "too_many",
        }
    except faces.InvalidImage:
        raise
    except Exception:
        log.exception("foto en el chat")
        return {
            "reply": "⚠️ No pude procesar la foto en este momento; no se guardó nada.",
            "action": "error",
        }
