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

## Detener la app

Este comando detiene los servicios y conserva los volúmenes de datos.

```sh
docker compose --profile app down
```
