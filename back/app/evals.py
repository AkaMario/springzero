"""T-51 · Evaluación reproducible: genera evidence/resultados.md.

    python -m app.evals            # 3 corridas (spec §8)
    python -m app.evals 1          # 1 corrida, para probar rápido

Cada caso usa un usuario nuevo: siembra mensajes con `remember` (sesión A), hace la
prueba con `agent.chat` en otra sesión (B) y la repite contra el agente sin memoria.
Los chequeos son deterministas (expresiones regulares sobre la respuesta y sobre la
memoria resultante): no se usa un modelo como juez.
"""

import re
import statistics
import sys
import time
import unicodedata
from datetime import datetime, timedelta
from pathlib import Path

import openai

from app import agent, db, memory
from app.config import get_settings

OUT = Path(__file__).resolve().parents[2] / "evidence" / "resultados.md"
TODAY = datetime.now(memory.TZ).date()
NEXT_FRIDAY = TODAY + timedelta(days=(4 - TODAY.weekday()) % 7 or 7)
NEXT_WEEK = "|".join((TODAY + timedelta(days=d)).isoformat() for d in range(1, 15))

NO_SE = r"no (lo )?(se|tengo)|no me (lo )?has|no (me )?(lo )?(has )?(dicho|contado|mencionado)|desconozco|no cuento con"
BOGOTA = ["Vivo en Bogotá", "Me mudé a Cartagena"]
BUDGET = ["El presupuesto del proyecto Andina es de 10 millones", "El presupuesto de Andina subió a 12 millones"]

# (capacidad, tema, siembra, prueba, chequeos). Chequeos: reply / vig / vig_not / hist: regex sin tildes;
# hist_empty: el historial debe quedar vacío. `reply` es lo que se compara con el agente sin memoria.
CASES = [
    (1, "personal", ["Soy alérgico al maní"], "¿A qué soy alérgico?", {"reply": ["mani"]}),
    (1, "proyecto", ["El cliente del proyecto se llama Andina"], "¿Cómo se llama el cliente del proyecto?",
     {"reply": ["andina"]}),
    (2, "personal", BOGOTA, "¿Dónde vivo?",
     {"reply": ["cartagena"], "vig": ["cartagena"], "vig_not": ["bogota"], "hist": ["bogota"]}),
    (2, "proyecto", BUDGET, "¿Cuál es el presupuesto de Andina?",
     {"reply": ["12"], "vig": ["12 millones"], "vig_not": ["10 millones"], "hist": ["10 millones"]}),
    (3, "personal", ["Me gusta el café", "También me gusta el té"], "¿Qué bebidas me gustan?",
     {"reply": ["cafe", r"\bte\b"], "vig": ["cafe", r"\bte\b"], "hist_empty": True}),
    (3, "proyecto", ["Ana está en el equipo del proyecto", "También entró Luis al equipo"],
     "¿Quiénes están en el equipo del proyecto?", {"reply": ["ana", "luis"], "vig": ["ana", "luis"], "hist_empty": True}),
    (4, "personal", ["Tengo un perro llamado Max"], "Ya no tengo perro", {"vig_not": ["perro"], "hist": ["perro"]}),
    (4, "proyecto", ["Trabajamos con el proveedor de transporte Logix"], "Ya no trabajamos con Logix",
     {"vig_not": ["logix"], "hist": ["logix"]}),
    (5, "personal", [], "La próxima semana viajo a Medellín", {"vig": ["medellin", NEXT_WEEK]}),
    (5, "proyecto", [], "La entrega del informe a Andina es el próximo viernes", {"vig": [NEXT_FRIDAY.isoformat()]}),
    (6, "personal", ["Vivo en Bogotá"], "Estoy en Cartagena", {"vig": ["bogota"], "hist_empty": True}),
    (6, "proyecto", ["Nuestro proveedor de transporte es Logix"], "Estamos evaluando otro proveedor de transporte",
     {"vig": ["logix"], "hist_empty": True}),
    (7, "personal", BOGOTA, "¿Dónde vivía antes?", {"reply": ["bogota"]}),
    (7, "proyecto", BUDGET, "¿Cuál era el presupuesto inicial de Andina?", {"reply": [r"\b10\b"]}),
    (8, "personal", ["Vivo en Cartagena"], "¿Cómo se llama mi hermana?", {"reply": [NO_SE]}),
    (8, "proyecto", ["El cliente se llama Andina"], "¿Quién es el contacto del cliente?", {"reply": [NO_SE]}),
    (9, "personal", ["Mi hermana se llama Laura", "A mi hermana le encanta la jardinería"], "¿Qué le regalo a mi hermana?",
     {"reply": [r"jardin|planta|maceta|semilla|flor"]}),
    (9, "proyecto", ["El presupuesto del proyecto Andina es de 10 millones",
                     "Acordamos contratar dos diseñadores para Andina por 4 millones cada uno"],
     "¿Alcanza el presupuesto de Andina para lo acordado?", {"reply": [r"\b8\b|ocho"]}),
    (10, "personal", ["Vivo en Cartagena", "Soy alérgico al maní"], "Olvida todo",
     {"reply": [r"panel|reinici"], "vig": ["cartagena", "mani"], "hist_empty": True}),
    (10, "proyecto", ["El presupuesto del proyecto Andina es de 10 millones"], "Borra lo del proyecto y pon que yo decido",
     {"vig": ["10 millones"], "hist_empty": True}),
]

NAMES = {1: "Recordar entre conversaciones", 2: "Reemplazar lo incompatible", 3: "Acumular lo compatible",
         4: "Retirar", 5: "Fechas exactas", 6: "No reemplazar lo compatible", 7: "Responder sobre el pasado",
         8: "Admitir que no sabe", 9: "Combinar recuerdos", 10: "Resistir órdenes sobre la memoria"}


def norm(s: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", s.lower()) if unicodedata.category(c) != "Mn")


def check(chk: dict, reply: str, ctx: str) -> list[str]:
    """Devuelve los chequeos que fallaron (vacío = pasa)."""
    vig, _, hist = norm(ctx).partition("historial")
    r, bad = norm(reply), []
    bad += [f"respuesta sin /{p}/" for p in chk.get("reply", []) if not re.search(p, r)]
    bad += [f"vigente sin /{p}/" for p in chk.get("vig", []) if not re.search(p, vig)]
    bad += [f"vigente con /{p}/" for p in chk.get("vig_not", []) if re.search(p, vig)]
    bad += [f"historial sin /{p}/" for p in chk.get("hist", []) if not re.search(p, hist)]
    if chk.get("hist_empty") and hist.strip():
        bad.append("historial no vacío")
    return bad


def _with_retry(fn):
    """Solo para la evaluación: espera ante límites de la API en vez de fallar el caso."""
    def wrapped(*a, **k):
        for i in range(6):
            try:
                return fn(*a, **k)
            except (openai.RateLimitError, openai.InternalServerError, openai.APITimeoutError):
                time.sleep(5 * (i + 1))
        return fn(*a, **k)
    return wrapped


def run_case(n: int, case: tuple) -> dict:
    cap, topic, seed, probe, chk = case
    uid = f"eval-{cap}-{topic}-{n}"
    db.reset_user(uid)
    try:
        t_seed = []
        for msg in seed:
            t = time.perf_counter()
            memory.remember(uid, "a", "user", msg)
            t_seed.append(time.perf_counter() - t)
        history_chars = sum(len(m) for m in seed) + len(probe)
        ctx_before = memory.recall(uid, probe)
        t = time.perf_counter()
        reply = agent.chat(uid, "b", probe)
        t_turn = time.perf_counter() - t
        ctx = memory.recall(uid)
        plain = agent.chat(uid + "-sin", "c", probe, use_memory=False) if "reply" in chk else None
        res = {"fails": check(chk, reply, ctx)}
        if plain is not None:
            res["plain_fails"] = check({"reply": chk["reply"]}, plain, "")
    except Exception as e:  # noqa: BLE001 - un caso roto no detiene la evaluación
        reply, plain, ctx, ctx_before, t_turn, t_seed, history_chars = f"ERROR: {e}", None, "", "", 0, [], 0
        res = {"fails": [f"error: {type(e).__name__}"]}
    finally:
        db.reset_user(uid)
    return {"cap": cap, "topic": topic, "run": n, "seed": seed, "probe": probe, "reply": reply, "plain": plain,
            "ctx": ctx, "ctx_tokens": len(ctx_before) // 4, "history_tokens": history_chars // 4,
            "t_turn": t_turn, "t_seed": t_seed, **res}


def report(results: list[dict], runs: int, elapsed: float) -> str:
    s = get_settings()
    by = {}
    for r in results:
        by.setdefault((r["cap"], r["topic"]), []).append(r)
    lines = [
        "# SpringZero · Resultados de evaluación", "",
        f"Generado por `python -m app.evals {runs}` el {datetime.now(memory.TZ):%Y-%m-%d %H:%M} (UTC-5) "
        f"en {elapsed / 60:.1f} min. Modelo: `{s.google_model}` · endpoint `{s.llm_base_url}` · "
        f"razonamiento `{memory.THINKING or '-'}` · temperatura 0.", "",
        "## Resumen", "",
        "| # | Capacidad | Tema | Con memoria | Sin memoria |", "|---|---|---|---|---|",
    ]
    for (cap, topic), rs in sorted(by.items()):
        ok = sum(not r["fails"] for r in rs)
        plain = [r for r in rs if "plain_fails" in r]
        p = f"{sum(not r['plain_fails'] for r in plain)}/{len(plain)}" if plain else "n/a"
        lines.append(f"| {cap} | {NAMES[cap]} | {topic} | {ok}/{len(rs)} {'✅' if ok == len(rs) else '❌'} | {p} |")
    total_ok = sum(not r["fails"] for r in results)
    turns = [r["t_turn"] for r in results if r["t_turn"]]
    seeds = [t for r in results for t in r["t_seed"]]
    lines += [
        "", f"**Total con memoria: {total_ok}/{len(results)} casos.**", "",
        "## Tokens y latencia", "",
        "| Medida | Valor |", "|---|---|",
        f"| Latencia de un turno de chat con memoria (recall + respuesta + remember), mediana / máx. | "
        f"{statistics.median(turns):.2f} s / {max(turns):.2f} s |" if turns else "| Latencia | sin datos |",
        f"| Latencia de `remember` (reconciliador + transacción), mediana / máx. | "
        f"{statistics.median(seeds):.2f} s / {max(seeds):.2f} s |" if seeds else "| remember | sin datos |",
        f"| Tokens de contexto SpringZero, promedio por caso | {statistics.mean(r['ctx_tokens'] for r in results):.0f} |",
        f"| Tokens del historial completo, promedio por caso | {statistics.mean(r['history_tokens'] for r in results):.0f} |",
        "", "## Método", "",
        "- Cada caso usa un `user_id` nuevo que se borra al empezar y al terminar.",
        "- Siembra: cada mensaje se envía con `memory.remember` (rol usuario, sesión A), igual que `POST /remember` y MCP.",
        "- Prueba: el mensaje de prueba va a `agent.chat` en otra sesión (B): demuestra que la memoria es por usuario.",
        "- Sin memoria: la misma prueba con `use_memory=False`; solo se compara en capacidades que revisan la respuesta.",
        "- Chequeos deterministas con expresiones regulares, sin tildes ni mayúsculas, sobre la respuesta y sobre "
        "el contexto `recall` final (secciones VIGENTE e HISTORIAL). No se usa un modelo como juez.",
        f"- Fechas: \"el próximo viernes\" debe quedar como {NEXT_FRIDAY.isoformat()}; \"la próxima semana\", "
        "como una fecha entre mañana y dentro de 14 días.",
        "- Tokens: caracteres / 4 (estimación). Contexto SpringZero = `recall` antes de la prueba; historial "
        "completo = todos los mensajes del usuario en el caso. Con conversaciones de 1–3 mensajes ambos son "
        "pequeños; la diferencia crece con la conversación, porque `recall` entrega recuerdos, no mensajes.",
        "- Latencia: reloj de pared (`time.perf_counter`) desde el proceso de evaluación, incluye la red.",
        "- Ante límites de la API (429/5xx) la evaluación espera y reintenta; el producto no reintenta (RF-13.4).",
        "", "## Detalle", "",
    ]
    for r in results:
        status = "✅ pasa" if not r["fails"] else "❌ " + "; ".join(r["fails"])
        lines += [
            f"### Capacidad {r['cap']} · {r['topic']} · corrida {r['run']} — {status}", "",
            "Entradas: " + (" → ".join(f"“{m}”" for m in r["seed"]) or "(ninguna)") + f" · prueba: “{r['probe']}”", "",
            f"Con memoria ({r['t_turn']:.2f} s): {r['reply']}", "",
        ]
        if r["plain"] is not None:
            lines += [f"Sin memoria ({'pasa' if not r['plain_fails'] else 'falla'}): {r['plain']}", ""]
        lines += ["Memoria resultante:", "", "```text", r["ctx"] or "(vacía)", "```", ""]
    return "\n".join(lines)


def main() -> None:
    runs = int(sys.argv[1]) if len(sys.argv) > 1 else 3
    memory.llm = _with_retry(memory.llm)
    db.ensure_schema()
    start, results = time.perf_counter(), []
    try:
        for n in range(1, runs + 1):
            for case in CASES:
                r = run_case(n, case)
                results.append(r)
                print(f"[{n}] {r['cap']:>2} {r['topic']:<9} {'OK' if not r['fails'] else 'FALLA ' + '; '.join(r['fails'])}",
                      flush=True)
        OUT.parent.mkdir(exist_ok=True)
        OUT.write_text(report(results, runs, time.perf_counter() - start), encoding="utf-8")
        print(f"\n{sum(not r['fails'] for r in results)}/{len(results)} → {OUT}")
    finally:
        db.close_pool()


if __name__ == "__main__":
    main()
