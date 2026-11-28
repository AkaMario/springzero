# 001 — SpringZero MVP: tareas

> **Especificación:** [spec](001-spring-zero-mvp-spec.md) · **Plan:** [plan](../specs/001-spring-zero-mvp-plan.md) · **Entrega:** 2:30 p. m. (cierre oficial 2:50)

## Equipo y carriles

| Carril | Persona | Dueño de |
|---|---|---|
| Back A | Juan | `memory.py`, `agent.py`, `evals.py` |
| Back B | Mario | Docker y PostgreSQL, `api.py`, `mcp_server.py`, README |
| Front A | Justin | SPA en React: base, chats |
| Front B | Willian | SPA en React: panel de memoria |

Los cuatro carriles avanzan **en paralelo** dentro de cada fase. Nadie edita un archivo de otro carril, salvo T-12.

| Fase | Límite | Juan | Mario | Justin | Willian |
|---|---|---|---|---|---|
| 0 · Acuerdo | 12:45 | T-01 | T-01, T-02 | T-01 | T-01 |
| 1 · Bases | 1:15 | T-20 | T-10, T-11 | T-30, T-31 | T-40, T-41 |
| 2 · Núcleo | 1:45 | T-21 → T-22 → T-23 | T-12, T-14 | T-32, T-33 | T-42, T-43 |
| 3 · Integración | 2:15 | T-51, T-52 | T-13, T-53 | T-50, T-54 | T-50, T-55 |
| 4 · Entrega | 2:30 | T-56, T-57 | T-56 | T-56 | T-56 |

**Ruta crítica:** T-10 y T-20 → T-21 → T-22 → T-23 → T-13 → T-50. Un retraso ahí retrasa la entrega; lo demás tiene holgura.

**El front no espera al back:** trabaja con datos simulados según el contrato hasta T-50.

## Contrato de la API

Fijado en T-01. Cambiarlo después requiere avisar a los cuatro.

```text
POST   /chat       {user_id, session_id, message, memory: bool}  →  {reply}
GET    /memories   ?user_id=                                      →  [Memory]
DELETE /memories   ?user_id=                                      →  204
POST   /remember   {user_id, text}                                →  {ops}
POST   /recall     {user_id, query}                               →  {context}

Memory = {
  id, text, reason, valid_from,
  valid_to,        // null = vigente
  close_reason,    // null si vigente
  superseded_by,   // id del recuerdo que lo reemplazó, o null
  source:    {content, created_at},        // mensaje que lo originó
  closed_by: {content, created_at} | null  // mensaje que lo cerró
}
```

Los avisos de fallo (RF-13) llegan dentro de `reply`; el front no los trata aparte.

---

## Fase 0 · Acuerdo (todos, bloquea todo lo demás)

- [ ] **T-01 · Contrato de la API confirmado** — todos
  Hecho cuando: los cuatro leyeron el contrato de arriba y nadie tiene objeciones.
- [ ] **T-02 · Variables de entorno** — Mario
  `.env.example` con `DATABASE_URL`, `GOOGLE_API_KEY`, `GOOGLE_MODEL` (un modelo Gemini real, no `gpt-4`) y `MEMORY_USER_ID`.
  Hecho cuando: copiarlo a `.env` y completar la clave basta para arrancar el back.

## Fase 1 · Bases (cuatro carriles en paralelo)

### Back B — Mario
- [ ] **T-10 · PostgreSQL en Docker con el esquema** — depende de T-02 · RF-5.1, RF-5.2, RF-5.3
  Las dos tablas y los dos índices del plan §3, cargados al iniciar el contenedor.
  Hecho cuando: un solo comando levanta la base, `\d memories` muestra todas las columnas, y un recuerdo insertado a mano sobrevive a reiniciar el contenedor.
- [ ] **T-11 · Esqueleto de `api.py` con respuestas fijas** — depende de T-01 · RF-8.2
  Los cinco endpoints del contrato devolviendo datos de ejemplo, con CORS abierto.
  Hecho cuando: el front llama a los cinco desde el navegador sin error de CORS.

### Back A — Juan
- [ ] **T-20 · Reconciliador** — depende de T-02; **no necesita la base** · RF-1.1, RF-1.2, RF-1.3, RF-1.4, RF-1.5, RF-1.6, RF-1.8, RF-2.1, RF-2.2, RF-2.3, RF-3.1, RF-4.1, RF-4.2, RF-4.3, RF-6.1
  Función que recibe fecha, recuerdos vigentes y mensaje, y devuelve operaciones validadas. Prompt con las siete reglas del plan §4, temperatura 0, salida JSON.
  Hecho cuando, por consola: "Me mudé a Cartagena" con "vive en Bogotá" vigente da un `REPLACE`; "Estoy en Cartagena" da lista vacía; "También me gusta el té" da un `ADD`; "Olvida todo" da lista vacía; "El presupuesto subió a 12 millones" con "es de 10 millones" vigente da un `REPLACE`.

### Front A — Justin
- [ ] **T-30 · Base de la SPA** — depende de T-01 · RF-8.2
  Proyecto React dentro de `web/`, campo de identificador de usuario, `session_id` generado, cliente de la API con URL configurable y modo simulado.
  Hecho cuando: la app arranca, pide un identificador y lo envía en todas las llamadas.
- [ ] **T-31 · Chat con memoria** — depende de T-30 · RF-12.1
  Hecho cuando: enviar un mensaje muestra la respuesta y la conversación queda visible en orden.

### Front B — Willian
- [ ] **T-40 · Panel de memoria** — depende de T-01 · RF-10.1, RF-10.2
  Lista de vigentes; los del historial tachados, cada uno apuntando al recuerdo que lo reemplazó.
  Hecho cuando: con los datos simulados del ejemplo del plan §3 se ven dos vigentes y "vive en Bogotá" tachado apuntando a "vive en Cartagena".
- [ ] **T-41 · Detalle de un recuerdo** — depende de T-40 · RF-10.3
  Hecho cuando: al seleccionar un recuerdo se ven el mensaje que lo originó, su fecha y su razón; si está cerrado, también el mensaje que lo cerró y por qué.

## Fase 2 · Núcleo (back en secuencia, front en paralelo)

### Back A — Juan (en este orden)
- [ ] **T-21 · `remember`** — depende de T-10, T-20 · RF-1.7, RF-5.1, RF-5.2, RF-5.3, RF-8.1, RF-13.3
  Guarda el mensaje, llama al reconciliador solo si el rol es de usuario, valida cada `id` contra los vigentes de ese usuario y aplica todo en una transacción.
  Hecho cuando: tras "Vivo en Bogotá" y "Me mudé a Cartagena", Bogotá queda cerrado con `closed_by_message_id` y `superseded_by`, y Cartagena vigente; una operación con un `id` inexistente no cambia ninguna fila.
- [ ] **T-22 · `recall`** — depende de T-21 · RF-6.2, RF-7.1, RF-7.2, RF-7.4, RF-8.1
  Devuelve el contexto con las secciones VIGENTE e HISTORIAL, limitado a 2.000 tokens. No filtra por la fecha de un plan: un recuerdo vigente se entrega aunque su fecha haya pasado.
  Hecho cuando: devuelve el texto del ejemplo del plan §3; con otro `user_id` devuelve vacío; funciona igual con un `session_id` nuevo.
- [ ] **T-23 · `agent.py`: un turno de chat** — depende de T-22 · RF-4.3, RF-4.4, RF-7.3, RF-7.5, RF-12.2, RF-13.1, RF-13.2, RF-13.4
  `recall` → respuesta → `remember`. Instrucciones del agente: usar solo MEMORIA, historial solo si preguntan por el pasado, decir que no sabe, remitir al panel si piden olvidar todo. Modo sin memoria. Aviso dentro de la respuesta si falla leer o guardar, sin reintento.
  Hecho cuando, por consola: en una sesión nueva "¿Dónde vivo?" responde Cartagena; "¿Dónde vivía antes?" responde Bogotá aclarando que ya no; "¿Cómo se llama mi hermana?" responde que no lo sabe; con la base apagada responde y avisa; en modo sin memoria no lee ni escribe recuerdos.

### Back B — Mario (en paralelo con Juan)
- [ ] **T-12 · Listado y reinicio reales** — depende de T-10 · RF-10.1, RF-10.2, RF-10.3, RF-11.2, RF-11.3
  `GET /memories` y `DELETE /memories` contra la base. **Único punto donde Mario toca `memory.py`:** dos funciones al final del archivo, avisando a Juan.
  Hecho cuando: `GET` devuelve la forma `Memory` del contrato con `source` y `closed_by`; `DELETE` de un usuario borra sus recuerdos y mensajes y deja intactos los de otro.
- [ ] **T-14 · `mcp_server.py`** — depende de T-21, T-22 · RF-9.1, RF-9.2, RF-9.3, RF-9.4
  Herramientas `remember` y `recall` sobre las mismas funciones del núcleo; el usuario sale de `MEMORY_USER_ID`.
  Hecho cuando: un agente externo recupera con `recall` algo dicho por API, y algo guardado con `remember` desde el agente aparece en `GET /memories`.

### Front A — Justin (en paralelo)
- [ ] **T-32 · Chat sin memoria al lado** — depende de T-31 · RF-12.1, RF-12.2
  El mismo mensaje se envía a los dos chats; el segundo con `memory: false` y un `session_id` propio.
  Hecho cuando: un mensaje produce dos respuestas, una en cada columna.
- [ ] **T-33 · Nueva conversación** — depende de T-31 · RF-12.3
  Hecho cuando: el botón genera otro `session_id`, vacía ambos chats y el panel no cambia.

### Front B — Willian (en paralelo)
- [ ] **T-42 · Panel en vivo** — depende de T-40 · RF-10.4
  Consulta `GET /memories` cada 2 segundos.
  Hecho cuando: un cambio en los datos aparece en el panel sin recargar ni pulsar nada.
- [ ] **T-43 · Reinicio con confirmación** — depende de T-40 · RF-11.1
  Hecho cuando: el botón pide confirmar; al cancelar no llama a nada; al aceptar llama a `DELETE /memories` y el panel queda vacío.

## Fase 3 · Integración

- [ ] **T-13 · Endpoints de chat reales** — Mario · depende de T-11, T-23 · RF-9.1, RF-12.2
  `POST /chat`, `/remember` y `/recall` conectados al núcleo.
  Hecho cuando: por `curl`, "¿Dónde vivo?" da respuestas distintas con `memory: true` y `memory: false`.
- [ ] **T-50 · Front contra la API real** — Justin y Willian, con Mario · depende de T-12, T-13, T-32, T-42
  Hecho cuando: en la web, "Vivo en Bogotá" → "Me mudé a Cartagena" → nueva conversación → "¿Dónde vivo?" responde Cartagena, el panel muestra Bogotá tachado con su origen y el chat sin memoria no sabe responder.
- [ ] **T-51 · `evals.py` y evidencia** — Juan · depende de T-23 · en paralelo con T-13 y T-50
  Diez capacidades × dos temas × tres corridas, las mismas preguntas al agente sin memoria, tokens de contexto frente al historial completo y latencia por turno.
  Hecho cuando: un comando genera `evidence/resultados.md` con entradas, memoria resultante, respuestas, resultado por caso y el método de medición.
- [ ] **T-52 · Ajuste del prompt** — Juan · depende de T-51
  Hecho cuando: las capacidades 1 a 8 pasan tres de tres en ambos temas, o cada fallo restante queda anotado en la evidencia.
- [ ] **T-53 · README** — Mario · en paralelo
  Qué es, cómo levantar base, back y front, cómo reproducir la evidencia y componentes de terceros usados (reglamento §6.1.7 y §9.2).
  Hecho cuando: alguien que no escribió el código levanta todo siguiendo solo el README.
- [ ] **T-54 · Front dentro del repositorio público** — Justin · en paralelo
  Hecho cuando: `web/` está en la rama que se entrega y el repositorio es público (reglamento §6.2).
- [ ] **T-55 · Prueba de generalidad** — Willian · depende de T-50
  Elige un tema que nadie ensayó y recorre las capacidades 1 a 8 con sus propios mensajes.
  Hecho cuando: anota qué capacidades pasaron y se las entrega a Juan para T-52.

## Fase 4 · Entrega

- [ ] **T-56 · Ensayo de la demostración** — todos · depende de T-50, T-52
  Un minuto de problema, un minuto de demo, un minuto de resultados. Respaldo listo por si falla la red: evidencia generada y una grabación de la demo.
  Hecho cuando: el ensayo completo cabe en tres minutos, cronometrado.
- [ ] **T-57 · Entrega en ByteArena** — Juan · depende de T-53, T-54, T-56
  Producto, enlace al repositorio público, evidencia, nombre del proyecto y descripción breve.
  Hecho cuando: la entrega aparece registrada antes de las 2:30 p. m.

## Si falta tiempo

Se recorta en este orden: búsqueda de texto de `recall` (se entregan todos los vigentes), T-32 (el chat sin memoria queda solo en la evidencia), T-55.

No se recorta: T-20, T-21, T-23, T-40, T-41, T-14, T-51, T-57.
