# Sprint Zero — frontend

Interfaz SPA para comparar respuestas de dos agentes y explorar recuerdos vigentes, historial, origen y cadena de cambios. Sigue la especificación de `../docs/001-spring-zero-mvp-spec.md`. La memoria y los agentes reales corresponden al backend.

El plan técnico propone ubicar la web en `web/`; esta implementación conserva `frontend/` para no mover el trabajo local existente. El equipo debe acordar la ubicación definitiva antes de integrar.

## Ejecutar

Requiere Node.js 24 o compatible con la versión instalada de Vite.

```powershell
cd frontend
npm.cmd install
npm.cmd run dev
```

Abrir la URL local indicada por Vite. Comprobaciones:

```powershell
npm.cmd run build
npm.cmd run lint
npm.cmd test
```

## Demo sin backend

Sin `VITE_API_BASE_URL`, se muestra un escenario **ficticio** persistido en `localStorage` por identificador: dos recuerdos vigentes y uno histórico enlazado, con mensajes de origen. El chat solo responde con un aviso ilustrativo; **no** genera respuestas de IA ni crea recuerdos. El reinicio elimina el escenario de ese identificador, no de otros. La versión anterior de la demo usaba otra clave de almacenamiento y no se modifica automáticamente.

Los identificadores no verifican identidad: dos personas con el mismo identificador comparten memoria en el backend del MVP. No usar información personal real, contraseñas ni datos sensibles; no colocar secretos en variables `VITE_`, que son visibles en el navegador.

## Conexión propuesta con backend

El backend actual en `../back/app/main.py` expone únicamente `GET /health`. El frontend muestra si ese endpoint responde; **eso no significa que el chat, la memoria o PostgreSQL estén listos**.

Para probar la conexión durante el desarrollo, copiar `frontend/.env.example` a `frontend/.env.local`, iniciar el backend en el puerto configurado por `APP_PORT` (8000 por defecto) e iniciar Vite. `VITE_API_BASE_URL=/api` utiliza el proxy de desarrollo de Vite; `BACKEND_PROXY_TARGET` indica la dirección del backend y debe actualizarse si cambia el puerto. El proxy no se aplica al build de producción ni a `vite preview`: allí se necesita un proxy equivalente o CORS configurado en el backend. No incluir credenciales en estas variables.

Sin `VITE_API_BASE_URL` se usa explícitamente la demo; con ella se usa el adaptador HTTP y **no** se hace fallback a la demo ante errores. El backend actual todavía no implementa las rutas de memoria o chat, por lo que responderán 404.

Los endpoints figuran en `../specs/001-spring-zero-mvp-plan.md`, pero sus estructuras HTTP aún no están especificadas. `src/services.ts` contiene este **contrato provisional** que debe coordinarse y adaptarse al backend real:

- `GET /memories?user_id=...` → `{ "memories": [Memory] }`. Cada memoria tiene `id`, `text`, `reason`, `valid_from`, `valid_to`, `source_message` y `closed_by_message` (objeto `{id, content, created_at}` o `null`), `close_reason` y `superseded_by`. El origen debe venir resuelto, no solo el ID.
- `POST /chat` → entrada `{ "user_id", "session_id", "message", "memory": true|false }`; salida `{ "response": "...", "warnings": ["..."] }` (`warnings` es opcional). Para cada envío se usan dos sesiones diferentes. El backend debe garantizar que el modo sin memoria no lee ni escribe recuerdos y enviar los avisos de fallo de lectura/guardado.
- `DELETE /memories?user_id=...` → cualquier respuesta 2xx; el backend debe borrar memoria, historial y conversaciones únicamente de ese usuario.

Los IDs PostgreSQL son `BIGINT`: el backend debe serializarlos como cadenas decimales para evitar pérdida de precisión en JavaScript. Por compatibilidad, el frontend también acepta números enteros seguros y normaliza ambos formatos como cadenas; los números fuera del rango seguro se rechazan.

El panel consulta cada dos segundos y muestra errores sin atribuirlos a una respuesta exitosa. El botón de nueva conversación cambia las sesiones y conserva la memoria. El reinicio solicita confirmación y solo limpia la vista tras recibir éxito. Al cambiar de usuario se descartan resultados de solicitudes anteriores.

Telegram, reconocimiento facial, caducidad y edición manual no forman parte del MVP descrito en la especificación actual. MCP es una integración del backend; la sección de agentes es informativa y no afirma que esté conectado.
