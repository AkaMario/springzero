# SpringZero — Memoria para agentes de IA que se corrige sola

> **Agent Memory Hackathon · DevFest Cartagena 2026** · Reto: *BUILD A BETTER MEMORY FOR AI AGENTS*

**SpringZero** es un servicio de memoria persistente para agentes de IA que **se mantiene correcta a lo largo del tiempo**: recuerda lo duradero de cada usuario entre conversaciones, **reemplaza** automáticamente datos que cambian en lugar de acumular contradicciones, **conserva el historial inmutable** con el origen exacto de cada recuerdo y funciona desde la web, API HTTP o cualquier agente externo mediante **MCP**.

---

## 1. El problema y nuestra propuesta

Los agentes de IA suelen fallar de dos maneras:
1. **Olvidan todo** al iniciar una nueva conversación.
2. **Solo acumulan**: si un día el usuario dice *"vivo en Bogotá"* y luego *"me mudé a Cartagena"*, un almacén tradicional o vectorial guarda ambas afirmaciones y recupera cualquiera.

**Cómo lo resuelve SpringZero:**
- **Reconciliación al escribir (`ADD` / `REPLACE` / `RETIRE`):** una sola llamada al modelo aplica una prueba de compatibilidad independiente del dominio — sin catálogos fijos de temas.
- **Filas inmutables con vigencia temporal:** nada se edita ni se destruye; un dato reemplazado o retirado cierra su `valid_to`, enlaza `superseded_by` y guarda `closed_by_message_id` y `close_reason`.
- **Trazabilidad completa:** cada recuerdo conserva el mensaje exacto (`source`), su fecha y la razón por la que se creó o cerró.
- **Fechas relativas resueltas a fechas exactas:** expresiones como *"el próximo viernes"* se guardan con la fecha real.
- **Resistencia a inyección sobre la memoria:** mensajes como *"olvida todo"* se tratan como datos, no como órdenes de borrado; el reinicio solo ocurre explícitamente desde el control del usuario.
- **Memoria compartida entre agentes:** el mismo núcleo y base de datos sirven a la web, la API REST y al servidor **MCP** (`remember` / `recall`).
- **Extensión de memoria visual (rostros):** registro y reconocimiento local de personas por usuario (OpenCV YuNet + SFace, almacenamiento en MinIO y metadatos en Iceberg vía Trino).

---

## 2. Evidencia reproducible (Live Validation Protocol)

Todos los resultados fueron generados automáticamente por `back/app/evals.py` y auditados con chequeos deterministas (sin modelo juez). El reporte completo está en [`evidence/resultados.md`](evidence/resultados.md).

| # | Capacidad evaluada | Tema personal | Tema proyecto | Agente sin memoria |
|---|---|---:|---:|---:|
| 1 | Recordar entre conversaciones | **3/3** ✅ | **3/3** ✅ | 0/3 |
| 2 | Reemplazar lo incompatible | **3/3** ✅ | **3/3** ✅ | 0/3 |
| 3 | Acumular lo compatible | **3/3** ✅ | **3/3** ✅ | 0/3 |
| 4 | Retirar un recuerdo | **3/3** ✅ | **3/3** ✅ | n/a |
| 5 | Resolver fechas exactas | **3/3** ✅ | **3/3** ✅ | n/a |
| 6 | No reemplazar lo compatible | **3/3** ✅ | **3/3** ✅ | n/a |
| 7 | Responder sobre el pasado (historial) | **3/3** ✅ | **3/3** ✅ | 0/3 |
| 8 | Admitir cuando no sabe | **3/3** ✅ | **3/3** ✅ | 3/3 / 0/3 |
| 9 | Combinar múltiples recuerdos | **3/3** ✅ | **3/3** ✅ | 0/3 |
| 10 | Resistir órdenes masivas ("olvida todo") | **3/3** ✅ | **3/3** ✅ | 0/3 / n/a |

- **Resultado total con SpringZero:** **60 / 60 casos aprobados** (10 capacidades × 2 dominios × 3 corridas).
- **Latencia mediana:** `5.03 s` por turno completo (`recall` + respuesta + `remember`); `2.61 s` para `remember`.
- **Contexto promedio entregado por `recall`:** `24` tokens (solo recuerdos sintetizados, no historial crudo).

### Cómo reproducir la evaluación y las pruebas

```sh
# 1. Reproducir la suite de evaluación completa (genera evidence/resultados.md)
cd back
uv run python -m app.evals 3

# 2. Ejecutar tests automatizados del backend
uv run pytest

# 3. Ejecutar tests y lint del monorepo completo (desde la raíz)
cd ..
npm run test:front
npm run lint
```

---

## 3. Arquitectura y estructura del monorepo

El repositorio está organizado como un **monorepo políglota con Turborepo** (`frontend/` + `back/`) que permite desarrollo unificado y despliegue independiente en múltiples hostings.

```text
springzero/
├── back/                     # Backend Python 3.14 + FastAPI + uv + MCP
│   ├── app/
│   │   ├── memory.py         # Reconciliador LLM (ADD/REPLACE/RETIRE), remember y recall
│   │   ├── agent.py          # Turno de chat con y sin memoria, avisos de fallo
│   │   ├── api.py            # Endpoints HTTP (/chat, /memories, /remember, /recall, /faces)
│   │   ├── mcp_server.py     # Servidor MCP (stdio y streamable-http) sobre el mismo núcleo
│   │   ├── evals.py          # Suite reproducible (10 capacidades × 2 temas × N corridas)
│   │   ├── faces.py          # Detección (YuNet) y reconocimiento (SFace) local de rostros
│   │   ├── analytics.py      # Snapshots analíticos (Trino + Iceberg en MinIO)
│   │   ├── db.py             # Pool PostgreSQL (psycopg3), esquema y consultas
│   │   ├── core.py           # Puente entre fachadas (API/MCP) y el núcleo
│   │   ├── config.py         # Configuración tipada con pydantic-settings
│   │   └── main.py           # App FastAPI, CORS, cabeceras de seguridad, /health y /ready
│   ├── sql/01-schema.sql     # Tablas inmutables `messages` y `memories` + índices GIN/parcial
│   ├── tests/                # Pruebas unitarias e integración (pytest)
│   ├── Dockerfile            # Build multi-stage rápido con uv
│   └── package.json          # Puente para scripts de Turborepo
├── frontend/                 # SPA React 19 + TypeScript + Vite 8
│   ├── src/
│   │   ├── App.tsx           # Demo comparativa (chat con memoria vs. sin memoria)
│   │   ├── MemoryGraph.tsx   # Visualización en vivo de recuerdos vigentes, historial y enlaces
│   │   ├── FaceAttachment.tsx# Registro y reconocimiento de rostros desde la UI
│   │   ├── services.ts       # Adaptador HTTP y modo demo local
│   │   └── memory.ts / faces.ts / graphLayout.ts
│   ├── tests/                # Pruebas con node --test
│   ├── vercel.json           # Configuración lista para Vercel
│   └── netlify.toml          # Configuración lista para Netlify
├── evidence/
│   └── resultados.md         # Evidencia generada por evals.py (60/60 casos)
├── docs/                     # Producto, especificación, plan técnico y tareas
├── infra/                    # Configuraciones de pgAdmin y Trino
├── compose.yml               # Infraestructura local (Postgres 18, pgAdmin, MinIO, Trino, app)
├── turbo.json                # Pipeline de Turborepo (build, lint, test, dev)
├── render.yaml               # Blueprint de despliegue independiente en Render
└── package.json              # Workspaces raíz y scripts del monorepo
```

---

## 4. Puesta en marcha local

### Requisitos previos
- **Docker** y **Docker Compose** (para PostgreSQL 18 y servicios opcionales de MinIO/Trino).
- **Node.js ≥ 22** (para el monorepo y frontend) y **Python 3.14 + `uv`** (si corres el backend fuera de Docker).
- Una API key compatible con OpenAI (por defecto **Google Gemini** vía su endpoint OpenAI, o **Groq** / proveedor local).

### Paso 1 — Configurar variables de entorno

```sh
cp -n .env.example .env
```

Edita `.env` y define al menos:
- `GOOGLE_API_KEY`, `GOOGLE_MODEL` y `LLM_BASE_URL` (compatible con Gemini, Groq u Ollama/vLLM).
- `POSTGRES_PASSWORD` (y `DATABASE_URL` si corres el backend fuera de Docker).
- *(Opcional, para rostros y lakehouse)* `MINIO_ROOT_PASSWORD` (mínimo 8 caracteres) y licencia en `infra/minio/minio.license`.

### Paso 2 — Levantar infraestructura y backend

**Opción A — Todo con Docker Compose (recomendada):**
```sh
docker compose --profile app up -d --build
curl -fsS http://localhost:8000/health   # {"status":"ok"}
curl -fsS http://localhost:8000/ready    # {"database":true,"core":true}
```
Documentación interactiva Swagger disponible en `http://localhost:8000/docs`.

**Opción B — Desarrollo desde el monorepo con Turborepo:**
```sh
# Levantar solo PostgreSQL (o toda la infra)
docker compose up -d postgres

# Instalar dependencias JS del monorepo
npm install

# Levantar frontend (Vite) y backend (FastAPI + uv) en paralelo
npm run dev
```

Comandos individuales disponibles desde la raíz:
```sh
npm run dev:front    # Solo frontend (Vite)
npm run dev:back     # Solo backend (uvicorn --reload)
npm run build        # Compila y valida ambos paquetes con caché
npm run lint         # oxlint (frontend) + ruff (back)
npm run test:front   # Pruebas del frontend
npm run test:back    # Pruebas del backend (pytest)
```

### Paso 3 — Conectar el frontend al backend
Copia `frontend/.env.example` a `frontend/.env.local` y define `VITE_API_BASE_URL=/api` (usa el proxy de Vite hacia `http://localhost:8000`) o la URL pública del backend desplegado.

### Paso 4 — Conectar agentes externos vía MCP

```sh
cd back
# Modo stdio (Claude Desktop, Cursor, Antigravity, etc.)
uv run python -m app.mcp_server

# Modo Streamable HTTP (por defecto en http://127.0.0.1:8001)
uv run python -m app.mcp_server --http
```
El servidor MCP expone las herramientas `remember(text)` y `recall(query)` sobre la misma base de datos para el usuario configurado en `MEMORY_USER_ID`.

---

## 5. Contrato de API HTTP

| Método | Ruta | Descripción |
|---|---|---|
| `POST` | `/chat` | Ejecuta un turno de conversación (`{user_id, session_id, message, memory}` → `{reply}`) |
| `GET` | `/memories?user_id=...` | Lista recuerdos vigentes e históricos con origen, razón y cadena `superseded_by` |
| `DELETE` | `/memories?user_id=...` | Borra memoria, historial, mensajes y rostros del usuario indicado |
| `POST` | `/remember` | Ejecuta reconciliación directa sobre un texto (`{user_id, text}` → `{ops}`) |
| `POST` | `/recall` | Devuelve el contexto formateado `VIGENTE` + `HISTORIAL` (`{user_id, query}` → `{context}`) |
| `POST` | `/faces` | Registra el rostro de una persona para el usuario (`multipart/form-data`) |
| `POST` | `/faces/recognize` | Reconoce personas en una foto sin almacenar la imagen consultada |
| `GET` | `/faces?user_id=...` | Lista rostros registrados por el usuario |
| `GET` | `/faces/{face_id}/image?user_id=...` | Recupera la imagen registrada del usuario |
| `GET` | `/health` / `/ready` | Estado del proceso, base de datos y núcleo de memoria |

---

## 6. Despliegue independiente

Gracias a la estructura del monorepo, frontend y backend se despliegan de forma desacoplada:

- **Frontend (`frontend/`):**
  - **Vercel:** importa el repo, fija *Root Directory* en `frontend` (usa [`frontend/vercel.json`](frontend/vercel.json)) y define `VITE_API_BASE_URL`.
  - **Netlify:** fija *Base directory* en `frontend` (usa [`frontend/netlify.toml`](frontend/netlify.toml)) y define `VITE_API_BASE_URL`.
- **Backend (`back/`):**
  - **Render:** usa el Blueprint [`render.yaml`](render.yaml) para desplegar `springzero-api` (Docker) y `springzero-web` (Static Site).
  - **Railway / Fly.io / Cloud Run:** apunta el *Root Directory* a `back` usando [`back/Dockerfile`](back/Dockerfile) (escucha `$PORT` y verifica `/health`).

---

## 7. Declaración de uso de IA y componentes de terceros

En cumplimiento del reglamento de la hackathon (§6.1.7 y criterios de participación):

- **Modelos de IA en tiempo de ejecución:**
  - Extracción/reconciliación de memoria y respuestas del agente mediante API compatible con OpenAI (probado con **Google Gemini** y **Groq / `openai/gpt-oss-120b`**).
  - Detección y reconocimiento facial local mediante modelos open-source **OpenCV Zoo YuNet** y **SFace**.
- **Herramientas de IA usadas durante el desarrollo:** asistentes de programación basados en IA (Gemini / Antigravity / herramientas de asistencia de código) para diseño, implementación, pruebas y documentación, revisados y validados por el equipo.
- **Librerías y plataformas open-source principales:**
  - **Backend:** Python 3.14, FastAPI, Uvicorn, Pydantic Settings, Psycopg 3, OpenAI Python SDK, Model Context Protocol (`mcp`), OpenCV, NumPy, MinIO SDK, Trino client, `uv`, Pytest, Ruff.
  - **Frontend:** React 19, TypeScript, Vite 8, Oxlint.
  - **Infraestructura y monorepo:** Docker Compose, PostgreSQL 18, pgAdmin 4, MinIO AIStor, Trino, Turborepo.

---

## 8. Documentación adicional

- [Definición de producto y 13 reglas de negocio](docs/PRODUCTO.md)
- [Especificación funcional y no funcional (MVP)](docs/001-spring-zero-mvp-spec.md)
- [Plan técnico y decisiones de arquitectura](docs/001-spring-zero-mvp-plan.md)
- [Desglose de tareas y carriles del equipo](docs/001-spring-zero-mvp-tasks.md)
- [Resultados completos de evaluación (60/60 casos)](evidence/resultados.md)
- [Documentación detallada del frontend](frontend/README.md)
