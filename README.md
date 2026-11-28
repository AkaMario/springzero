# SpringZero

SpringZero guarda los recuerdos de cada usuario, actualiza los datos que cambian y conserva su historial.

## Levantar la app con Docker Compose

Ejecuta los comandos desde la raíz del repositorio, con Docker en ejecución y Docker Compose instalado.

1. Si es la primera vez que levantas la app, crea el archivo de configuración con `cp -n .env.example .env`. Este comando conserva tu `.env` si ya existe.
2. Define `POSTGRES_PASSWORD` y `MINIO_ROOT_PASSWORD` en `.env`. Usa al menos ocho caracteres para la contraseña de MinIO.
3. Coloca tu licencia válida de MinIO AIStor en `infra/minio/minio.license`. Si necesitas crear el directorio, ejecuta `mkdir -p infra/minio`.

Para construir el backend FastAPI y arrancarlo junto con PostgreSQL, pgAdmin, MinIO y Trino, ejecuta el siguiente comando.

```sh
docker compose --profile app up -d --build
```

## Comprobar el arranque

```sh
docker compose --profile app ps -a
```

El servicio `minio-init` crea los buckets y termina con `Exited (0)`. Cuando `app` indique `healthy`, comprueba que la API responda.

```sh
curl -fsS http://localhost:8000/health
```

La respuesta esperada es `{"status":"ok"}`. Puedes explorar la API en [Swagger UI](http://localhost:8000/docs). Si cambiaste `APP_PORT` en `.env`, usa ese puerto en ambas direcciones.

Para seguir los registros durante el arranque, ejecuta `docker compose --profile app logs -f`.

## Pruebas del backend de Mario

Desde la raíz del repositorio, con `uv` y Docker Compose instalados, ejecuta la suite de aceptación.

```sh
cd back
TEST_POSTGRES_DOCKER=1 uv run --locked python -m pytest -q tests/test_mario.py
```

Las pruebas comprueban la plantilla de entorno (T-02), el contrato HTTP y CORS (T-01/T-11), la persistencia tras reiniciar PostgreSQL (T-10) y el listado y borrado por usuario (T-12). Para chat y el intercambio de escrituras HTTP ↔ MCP (T-13/T-14) se usa un núcleo de prueba. Otro caso arranca el servidor MCP real por `stdio`, consulta un recuerdo sembrado en PostgreSQL, reinicia la memoria por HTTP y comprueba que el mismo agente ve los cambios.

Los casos de T-12 también fuerzan un fallo en mitad del borrado, coordinan lecturas y reinicios simultáneos de usuarios con identificadores parecidos y comprueban el historial con 1.000 recuerdos vigentes.

La suite crea su propio proyecto de Compose con PostgreSQL, usa un puerto local disponible y elimina su volumen al terminar. Para ejecutar también las pruebas preexistentes, omite `tests/test_mario.py` del comando. Sin `TEST_POSTGRES_DOCKER=1`, pytest omite los casos que necesitan PostgreSQL.

## Detener la app

Este comando detiene los servicios y conserva los volúmenes de datos.

```sh
docker compose --profile app down
```
