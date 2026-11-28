# syntax=docker/dockerfile:1.7
# Backend de SpringZero: FastAPI + Postgres + Gemini (API OpenAI) + Trino + MCP.
# Build rápido: caché de uv entre builds y capa de dependencias separada del
# código. Runtime mínimo: solo el venv y el código, sin uv ni compiladores.

ARG PYTHON_VERSION=3.14

# ---------- 1. Dependencias ----------
FROM python:${PYTHON_VERSION}-slim AS build
COPY --from=ghcr.io/astral-sh/uv:0.13 /uv /usr/local/bin/uv

ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_PYTHON_DOWNLOADS=never \
    UV_PROJECT_ENVIRONMENT=/app/.venv

WORKDIR /app

# Solo se rehace si cambian pyproject.toml o uv.lock.
# Todas las dependencias (psycopg[binary], uvloop, etc.) traen wheels:
# no hace falta gcc ni libpq en la imagen.
RUN --mount=type=cache,target=/root/.cache/uv \
    --mount=type=bind,source=pyproject.toml,target=pyproject.toml \
    --mount=type=bind,source=uv.lock,target=uv.lock \
    uv sync --locked --no-dev --no-install-project

# ---------- 2. Runtime ----------
FROM python:${PYTHON_VERSION}-slim AS runtime

RUN groupadd --system app && useradd --system --gid app --no-create-home app

WORKDIR /app
COPY --from=build --chown=app:app /app/.venv /app/.venv
COPY --chown=app:app sql ./sql
COPY --chown=app:app app ./app

ENV PATH="/app/.venv/bin:$PATH" \
    PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PORT=8000 \
    WEB_CONCURRENCY=2

USER app
EXPOSE 8000

HEALTHCHECK --interval=10s --timeout=3s --start-period=10s --retries=3 \
  CMD ["python", "-c", "import os,urllib.request;urllib.request.urlopen(f'http://127.0.0.1:{os.environ[\"PORT\"]}/health',timeout=2)"]

# --proxy-headers para funcionar detrás de un proxy/túnel en la demo.
CMD ["sh", "-c", "exec uvicorn app.main:app --host 0.0.0.0 --port \"$PORT\" --workers \"$WEB_CONCURRENCY\" --proxy-headers"]
