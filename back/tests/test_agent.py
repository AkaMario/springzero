"""T-23: cableado del turno de chat, sin base ni modelo."""

import pytest

from app import agent, memory


def boom(*a, **k):
    raise RuntimeError("caído")


@pytest.fixture
def calls(monkeypatch):
    log = []
    monkeypatch.setattr(memory, "recall", lambda *a, **k: log.append("recall") or "VIGENTE:\n- x")
    monkeypatch.setattr(memory, "remember", lambda *a, **k: log.append(("remember", a[2])) or [])
    monkeypatch.setattr(memory, "llm", lambda system, prompt, **k: log.append("llm") or "ok")
    return log


def test_turno_con_memoria(calls):
    assert agent.chat("u", "s", "hola") == "ok"
    assert calls == ["recall", "llm", ("remember", "user"), ("remember", "assistant")]


def test_sin_memoria_no_lee_ni_escribe(calls):
    assert agent.chat("u", "s", "hola", use_memory=False) == "ok"
    assert calls == ["llm"]


def test_base_caida_responde_y_avisa(calls, monkeypatch):
    monkeypatch.setattr(memory, "recall", boom)
    monkeypatch.setattr(memory, "remember", boom)
    reply = agent.chat("u", "s", "hola")
    assert reply.startswith("ok") and agent.RECALL_FAILED in reply and agent.SAVE_FAILED in reply
