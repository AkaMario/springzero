# Sprint Zero — frontend

Interfaz SPA para conversar con un agente con memoria y explorar recuerdos vigentes, historial, origen y cadena de cambios. La memoria y el agente real corresponden al backend.

En Memoria, el selector permite alternar entre el panel y la red interactiva. Cada nodo representa un recuerdo y las flechas muestran únicamente reemplazos explícitos (`superseded_by`), no relaciones semánticas inferidas ni una red neuronal real. Seleccionar un nodo abre su detalle; la red incluye recuerdos vigentes e históricos y permite acercar o alejar la vista.

La skill de diseño [Taste Skill](https://github.com/Leonxlnx/taste-skill) está instalada para el proyecto en `../.github/skills/design-taste-frontend` (versión 2.5.1, licencia MIT). Para que el agente la descubra, abre `springzero` como carpeta de trabajo y reinicia la sesión si es necesario.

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

## Conexión con backend

El backend actual en `../back/app/main.py` expone únicamente `GET /health`. El frontend muestra si ese endpoint responde; **eso no significa que el chat, la memoria o PostgreSQL estén listos**.

Para probar la conexión durante el desarrollo, copiar `frontend/.env.example` a `frontend/.env.local`, iniciar el backend en el puerto configurado por `APP_PORT` (8000 por defecto) e iniciar Vite. `VITE_API_BASE_URL=/api` utiliza el proxy de desarrollo de Vite; `BACKEND_PROXY_TARGET` indica la dirección del backend y debe actualizarse si cambia el puerto. El proxy no se aplica al build de producción ni a `vite preview`: allí se necesita un proxy equivalente o CORS configurado en el backend. No incluir credenciales en estas variables.

Sin `VITE_API_BASE_URL` se usa explícitamente la demo; con ella se usa el adaptador HTTP y **no** se hace fallback a la demo ante errores. El backend actual todavía no implementa las rutas de memoria o chat, por lo que responderán 404.

El adaptador HTTP sigue el contrato acordado en `../docs/001-spring-zero-mvp-tasks.md`. El backend disponible todavía debe implementarlo y validarse en conjunto:

- `GET /memories?user_id=...` → `[Memory]`. Cada memoria tiene `id`, `text`, `reason`, `valid_from`, `valid_to`, `source` (`{content, created_at}`), `closed_by` (el mismo objeto o `null`), `close_reason` y `superseded_by`.
- `POST /chat` → entrada `{ "user_id", "session_id", "message", "memory": true }`; salida `{ "reply": "..." }`. Los avisos de fallo llegan dentro de `reply`. El frontend muestra Markdown (incluyendo listas, tablas y bloques de código), sin ejecutar HTML ni cargar imágenes externas de las respuestas.
- `DELETE /memories?user_id=...` → `204` sin contenido; el backend debe borrar memoria, historial y conversaciones únicamente de ese usuario.

Los IDs PostgreSQL son `BIGINT`: el backend debe serializarlos como cadenas decimales para evitar pérdida de precisión en JavaScript. Por compatibilidad, el frontend también acepta números enteros seguros y normaliza ambos formatos como cadenas; los números fuera del rango seguro se rechazan.

El panel consulta cada dos segundos y muestra errores sin atribuirlos a una respuesta exitosa. La conversación está disponible desde que se abre la página; nueva conversación genera otra sesión y conserva la memoria. Los mensajes visibles solo se mantienen en la página actual, no hay una lista de chats persistidos. El reinicio solicita confirmación y solo limpia la vista tras recibir éxito. Al cambiar de usuario se descartan resultados de solicitudes anteriores.

## Personas por foto

En una conversación, **Buscar persona por foto** permite tomar una foto con la cámara o seleccionar un JPEG, PNG o WebP. La cámara requiere permiso y HTTPS o localhost; se apaga al cerrar el panel, cambiar de usuario o salir de la conversación. La imagen se envía solo al confirmar el consentimiento y pulsar la acción; no se adjunta al mensaje de chat ni se comparte automáticamente con el agente.

El frontend sigue el contrato de rostros actualmente disponible en la rama `backend`, todavía no integrada en `develop`:

- `POST /faces/recognize`: formulario multipart con `user_id` e `image`; responde `{people: [{bbox, name, face_id, similarity}]}`. El backend indica que no guarda la foto de búsqueda; una persona desconocida tiene `name: null`.
- `POST /faces`: formulario multipart con `user_id`, `name` e `image`; registra una sola cara y guarda la foto y los datos faciales en el backend. El servicio requiere `FACES_ENABLED` y sus modelos y dependencias configurados. El reinicio de memoria también elimina los rostros cuando la función está habilitada.

El modo demo no procesa imágenes. Las coincidencias no son verificaciones de identidad y pueden fallar. Como el identificador de usuario no autentica a nadie, usa solo imágenes de prueba consentidas y no subas datos biométricos reales o sensibles. Los errores del backend se muestran sin inventar resultados.

Telegram, caducidad y edición manual no forman parte del MVP descrito en la especificación actual. MCP es una integración del backend; la sección de agentes es informativa y no afirma que esté conectado.
