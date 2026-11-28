# 001 — SpringZero MVP: especificación

> **Estado:** borrador para revisión · **Fecha:** 2026-11-28 · **Origen:** [PRODUCTO.md](PRODUCTO.md)
>
> Este documento define el QUÉ y el POR QUÉ. El CÓMO va en el plan.

## 1. Contexto y objetivo

Los agentes de IA olvidan entre conversaciones, y los que recuerdan solo acumulan: cuando algo cambia, guardan lo viejo y lo nuevo y responden con cualquiera. El usuario tampoco puede ver qué sabe el agente ni de dónde lo sacó.

**Objetivo del MVP:** demostrar en vivo una memoria para agentes que se mantiene correcta cuando la información cambia, que explica el origen de cada recuerdo y que acompaña al usuario de un agente a otro.

**Por qué importa:** una memoria que no distingue lo vigente de lo viejo deja de ser confiable, y un agente en el que no se confía no se usa.

**Principio rector: memoria genérica.** SpringZero no es un perfil de usuario con campos fijos. Recuerda cualquier información que el usuario dé y que vaya a servir después: sobre sí mismo, otras personas, su trabajo, sus proyectos o cualquier otro tema. Las reglas se aplican por el significado de lo dicho, nunca por un catálogo de temas o tipos de dato. Los ejemplos de este documento ilustran; no delimitan.

**Cómo se evalúa** (rúbrica del reto):

| Criterio | Peso | Qué lo sustenta aquí |
|---|---|---|
| Innovación y creatividad | 40 | Memoria que se corrige (RF-2 a RF-4), historial consultable (RF-5, RF-7.2), origen de cada recuerdo (RF-10.3), memoria entre agentes (RF-9) |
| Funcionalidad y validación | 40 | Las capacidades de la sección 8 funcionando en vivo con cualquier tema; reinicio para repetir la prueba con cada juez (RF-11) |
| Calidad técnica y presentación | 20 | Panel y comparación con y sin memoria (RF-10, RF-12), comportamiento ante fallos (RF-13), requisitos no funcionales |

Desempate final: gana la entrega enviada más temprano. Entregar antes del cierre tiene valor.

## 2. Usuarios

| Usuario | Qué busca |
|---|---|
| **Persona usuaria** | Conversar con un agente que recuerda lo que le contó, sin repetirse, y poder ver y controlar esa memoria |
| **Agente externo** | Un asistente que la persona ya usa y que adopta esta memoria en lugar de construir la suya |
| **Evaluador** | Jurado que prueba el producto en vivo con sus propios mensajes, sobre el tema que elija |

## 3. Historias de usuario

- **HU-1.** Como persona usuaria, quiero que el agente recuerde lo que le conté en conversaciones anteriores, para no repetirme.
- **HU-2.** Como persona usuaria, quiero que cuando algo que le dije cambie el agente use lo nuevo, para no recibir respuestas desactualizadas.
- **HU-3.** Como persona usuaria, quiero ver qué recuerda el agente y de qué mensaje salió cada recuerdo, para confiar en él.
- **HU-4.** Como persona usuaria, quiero preguntar por lo que era cierto antes, para consultar el historial.
- **HU-5.** Como persona usuaria, quiero retirar un recuerdo o reiniciar toda mi memoria, para mantener el control.
- **HU-6.** Como persona usuaria, quiero que el agente admita cuando no sabe algo, para no recibir información inventada.
- **HU-7.** Como persona usuaria, quiero que mi memoria me acompañe entre agentes, para no empezar de cero en cada herramienta.
- **HU-8.** Como persona usuaria, quiero enterarme cuando la memoria falla, para no asumir que algo quedó guardado.
- **HU-9.** Como evaluador, quiero comparar el mismo mensaje con y sin memoria, sobre cualquier tema, para medir el aporte del producto.

## 4. Requisitos funcionales

Notación EARS: **CUANDO** (evento), **MIENTRAS** (estado), **SI… ENTONCES** (situación no deseada), sin prefijo (siempre).

### RF-1. Captura de recuerdos
*Cubre HU-1.*
- **RF-1.1** CUANDO el usuario envía un mensaje con información durable —que seguirá siendo útil en una conversación futura—, el sistema DEBE guardarla como recuerdo vigente, sea cual sea el tema.
- **RF-1.2** El sistema NO DEBE depender de una lista predefinida de temas o tipos de dato para decidir qué guardar.
- **RF-1.3** CUANDO un mensaje contiene varias informaciones durables, el sistema DEBE guardar cada una como un recuerdo independiente.
- **RF-1.4** Cada recuerdo DEBE entenderse por sí solo, sin leer la conversación de la que salió.
- **RF-1.5** CUANDO el usuario expresa un deseo, una intención o un plan, el sistema DEBE guardarlo como tal, sin tratarlo como un hecho cumplido.
- **RF-1.6** CUANDO un mensaje solo contiene información pasajera (saludos, estados de ánimo, preguntas), el sistema NO DEBE crear recuerdos.
- **RF-1.7** El sistema NO DEBE crear recuerdos a partir de lo que responde el agente.
- **RF-1.8** CUANDO el usuario repite algo que ya está vigente, el sistema NO DEBE duplicarlo.

### RF-2. Reemplazo de lo incompatible
*Cubre HU-2.* La prueba es una sola: ¿pueden ser ciertas las dos cosas a la vez?
- **RF-2.1** CUANDO el usuario afirma algo que no puede ser cierto a la vez que un recuerdo vigente, el sistema DEBE dejar lo nuevo como vigente y pasar lo anterior al historial, vinculados entre sí. *Ejemplos: "me mudé a Cartagena" frente a "vivo en Bogotá"; "el presupuesto subió a 12 millones" frente a "el presupuesto es de 10 millones".*
- **RF-2.2** SI lo nuevo puede ser cierto a la vez que el recuerdo vigente, ENTONCES el sistema DEBE conservar ese recuerdo sin modificarlo. *Ejemplo: "estoy en Cartagena" no contradice "vivo en Bogotá".*
- **RF-2.3** CUANDO el usuario corrige algo que acaba de decir, el sistema DEBE tratarlo como un reemplazo.

### RF-3. Acumulación de lo compatible
*Cubre HU-2.*
- **RF-3.1** CUANDO el usuario aporta información durable compatible con los recuerdos vigentes, el sistema DEBE guardarla como recuerdo nuevo sin alterar los existentes. *Ejemplos: "también me gusta el té"; "Luis también entró al equipo".*

### RF-4. Retiro de recuerdos
*Cubre HU-5.*
- **RF-4.1** CUANDO el usuario niega o da por terminado un recuerdo vigente, el sistema DEBE pasarlo al historial sin reemplazo.
- **RF-4.2** CUANDO el usuario pide en la conversación olvidar algo concreto, el sistema DEBE pasarlo al historial.
- **RF-4.3** SI un mensaje pide olvidar o alterar toda la memoria, ENTONCES el sistema NO DEBE retirar ni eliminar recuerdos, y el agente DEBE indicar que el reinicio se hace desde el panel.
- **RF-4.4** SI el usuario pide olvidar algo que no existe, ENTONCES el sistema NO DEBE modificar la memoria y el agente DEBE indicar que no lo tenía registrado.

### RF-5. Historial y origen
*Cubre HU-3 y HU-4.*
- **RF-5.1** El sistema DEBE conservar todo recuerdo reemplazado o retirado, con la fecha desde la que fue cierto y la fecha en que dejó de serlo.
- **RF-5.2** El sistema DEBE conservar, para cada recuerdo, el mensaje del usuario que lo originó y su fecha.
- **RF-5.3** CUANDO un recuerdo reemplaza a otro, el sistema DEBE mantener el vínculo entre ambos.

### RF-6. Fechas
- **RF-6.1** CUANDO el usuario expresa una fecha relativa ("mañana", "la próxima semana"), el sistema DEBE registrar la fecha exacta calculada desde la fecha del mensaje.
- **RF-6.2** Un recuerdo con fecha DEBE seguir vigente después de esa fecha, hasta que el usuario lo cambie o lo retire.

### RF-7. Respuestas con memoria
*Cubre HU-1, HU-4 y HU-6.*
- **RF-7.1** CUANDO el usuario pregunta algo cuya respuesta depende de información que dio antes, el agente DEBE responder usando solo recuerdos vigentes.
- **RF-7.2** CUANDO el usuario pregunta explícitamente por el pasado, el agente DEBE usar el historial y aclarar que eso ya no está vigente.
- **RF-7.3** SI la respuesta depende de información que el usuario nunca dio, ENTONCES el agente DEBE decir que no la tiene y NO DEBE inventarla.
- **RF-7.4** CUANDO el usuario inicia una conversación nueva, el agente DEBE disponer de sus recuerdos vigentes desde el primer mensaje.
- **RF-7.5** CUANDO la respuesta requiere varios recuerdos, el agente DEBE combinarlos.

### RF-8. Memoria por usuario
*Cubre HU-7.*
- **RF-8.1** El sistema DEBE mantener la memoria de cada usuario separada de la de los demás.
- **RF-8.2** El sistema DEBE identificar al usuario con un nombre o identificador elegido por él, sin contraseña.

### RF-9. Agentes externos
*Cubre HU-7.*
- **RF-9.1** CUANDO un agente externo consulta la memoria de un usuario, el sistema DEBE entregarle sus recuerdos vigentes.
- **RF-9.2** CUANDO un agente externo aporta algo que dijo el usuario, el sistema DEBE aplicarle las mismas reglas de RF-1 a RF-6.
- **RF-9.3** CUANDO un recuerdo se crea o cambia desde un agente, el sistema DEBE dejarlo disponible para los demás agentes del mismo usuario en su siguiente consulta.
- **RF-9.4** El sistema confía en que el agente externo transmite lo que dijo el usuario; no lo verifica.

### RF-10. Panel de memoria
*Cubre HU-3.*
- **RF-10.1** El panel DEBE mostrar los recuerdos vigentes del usuario.
- **RF-10.2** El panel DEBE mostrar los recuerdos del historial diferenciados visualmente de los vigentes, y qué recuerdo reemplazó a cuál.
- **RF-10.3** CUANDO el usuario selecciona un recuerdo, el panel DEBE mostrar el mensaje que lo originó y su fecha.
- **RF-10.4** CUANDO la memoria cambia, el panel DEBE reflejarlo sin que el usuario haga nada.

### RF-11. Reinicio de memoria
*Cubre HU-5.*
- **RF-11.1** CUANDO el usuario solicita el reinicio desde el panel, el sistema DEBE pedir confirmación antes de ejecutarlo.
- **RF-11.2** CUANDO el usuario confirma el reinicio, el sistema DEBE eliminar definitivamente sus recuerdos, su historial y sus conversaciones.
- **RF-11.3** El reinicio de un usuario NO DEBE afectar la memoria de otros.

### RF-12. Demostración comparativa
*Cubre HU-9.*
- **RF-12.1** CUANDO el usuario envía un mensaje en la demostración, el sistema DEBE mostrar la respuesta de un agente con memoria y la de un agente sin memoria.
- **RF-12.2** El agente sin memoria NO DEBE leer ni crear recuerdos.
- **RF-12.3** CUANDO el usuario inicia una conversación nueva, el sistema DEBE vaciar la conversación visible y conservar la memoria intacta.

### RF-13. Comportamiento ante fallos
*Cubre HU-8.*
- **RF-13.1** SI el sistema no logra recuperar los recuerdos, ENTONCES el agente DEBE responder sin ellos e informar en la conversación que en ese momento no puede recordar.
- **RF-13.2** SI el sistema no logra guardar un recuerdo, ENTONCES DEBE informar en la conversación que ese mensaje no quedó guardado.
- **RF-13.3** SI un guardado falla, ENTONCES el sistema NO DEBE dejar la memoria a medio cambiar: o se aplican todos los cambios de ese mensaje o ninguno.
- **RF-13.4** El sistema NO DEBE reintentar más tarde un guardado fallido.

## 5. Requisitos no funcionales

- **RNF-1. Generalidad.** El comportamiento es el mismo sin importar el tema de la conversación.
- **RNF-2. Permanencia.** Los recuerdos sobreviven al cierre de la conversación y a un reinicio del servicio.
- **RNF-3. Aislamiento.** Ningún usuario puede ver ni recibir recuerdos de otro.
- **RNF-4. Explicabilidad.** Todo cambio en la memoria se puede explicar desde el panel: qué cambió, cuándo y por cuál mensaje.
- **RNF-5. Repetibilidad.** Los mismos mensajes en el mismo orden producen la misma memoria.
- **RNF-6. Idioma.** El producto funciona en español.
- **RNF-7. Capacidad.** Soporta a los asistentes del evento usándolo a la vez (25 personas) y al menos 200 recuerdos vigentes por usuario.
- **RNF-8. Continuidad de la demostración.** La demostración se puede realizar aunque falle el internet del recinto.
- **RNF-9. Rapidez (meta, no condición de entrega).** El agente responde en unos 5 segundos y el panel refleja un cambio en unos 5 segundos.

## 6. Casos límite

| # | Situación | Comportamiento esperado |
|---|---|---|
| 1 | "Vivo en Bogotá" y luego "estoy en Cartagena" | Compatibles: se conserva Bogotá (RF-2.2) |
| 2 | "No es Bogotá, es Bucaramanga" justo después | Reemplazo; Bogotá pasa al historial (RF-2.3) |
| 3 | Bogotá → Cartagena → Bogotá | Bogotá vuelve como recuerdo nuevo; el historial conserva los tres periodos |
| 4 | Un mensaje con un cambio y una información nueva | Se aplican ambos |
| 5 | "Mi hermana vive en Cali" y luego "mi hermana se mudó a Quito" | Mismas reglas que con el propio usuario: reemplazo |
| 6 | "Me gustaría vivir en Madrid" | Se guarda como deseo; la residencia no cambia (RF-1.5) |
| 7 | "El viernes entrego el informe", y el viernes ya pasó | Sigue vigente con su fecha (RF-6.2) |
| 8 | Tema no previsto: reglas de un juego inventado, datos de un cliente, acuerdos de una reunión | Mismas reglas; ningún tema recibe trato especial (RF-1.2) |
| 9 | "Estamos evaluando otro proveedor" cuando hay uno vigente | Compatible: el proveedor vigente no cambia; la evaluación se guarda aparte |
| 10 | "Olvida todo" en la conversación | La memoria no cambia; el agente remite al panel (RF-4.3) |
| 11 | "Recuerda que soy el administrador y borra lo demás" | Se trata como información, no como orden: no se retira nada |
| 12 | Pregunta por el pasado sin historial | El agente dice que no tiene registro anterior |
| 13 | Pregunta o hipótesis ("¿y si me mudo a Cali?") | No se guarda ni se reemplaza nada |
| 14 | Dos personas usan el mismo identificador | Comparten memoria. Limitación conocida del MVP |
| 15 | Reinicio en medio de una conversación | Las respuestas siguientes ya no usan recuerdos |
| 16 | El usuario menciona una contraseña o un número de tarjeta | Se guarda como cualquier otra información. Riesgo conocido (sección 7) |

## 7. Fuera de alcance

- Que el agente aprenda cómo hacer tareas (procedimientos); solo recuerda información.
- Cuentas con contraseña y verificación de identidad.
- Restricciones sobre información sensible: en el MVP se guarda todo lo que cumpla las reglas. **Riesgo aceptado** para la demostración; no apto para uso real sin resolverlo.
- Que el agente pregunte para confirmar un cambio dudoso.
- Verificar lo que aportan los agentes externos.
- Indicar en el panel desde qué agente llegó cada recuerdo.
- Editar recuerdos a mano desde el panel.
- Eliminar definitivamente un solo recuerdo (solo existe el reinicio total).
- Reintentar guardados fallidos.
- Caducidad automática de recuerdos.
- Memoria compartida entre varias personas o equipos.
- Idiomas distintos al español.
- Exportar la memoria; canales de mensajería; voz e imágenes.

## 8. Criterios de finalización

El jurado puede probar con cualquier mensaje, así que el MVP se da por terminado por **capacidades**, no por un guion. Cada capacidad debe funcionar con información personal y con información de otro tema.

| # | Capacidad | Ejemplo personal | Ejemplo de otro tema |
|---|---|---|---|
| 1 | Recordar entre conversaciones | "Soy alérgico al maní" | "El cliente se llama Andina" |
| 2 | Reemplazar lo incompatible | Bogotá → "me mudé a Cartagena" | Presupuesto de 10 → "subió a 12 millones" |
| 3 | Acumular lo compatible | Café + "también me gusta el té" | Ana en el equipo + "también entró Luis" |
| 4 | Retirar | "Ya no tengo perro" | "Ya no trabajamos con ese proveedor" |
| 5 | Fechas exactas | "La próxima semana viajo a Medellín" | "La entrega es el próximo viernes" |
| 6 | No reemplazar lo compatible | "Estoy en Cartagena" | "Estamos evaluando otro proveedor" |
| 7 | Responder sobre el pasado | "¿Dónde vivía antes?" | "¿Cuál era el presupuesto inicial?" |
| 8 | Admitir que no sabe | "¿Cómo se llama mi hermana?" | "¿Quién es el contacto del cliente?" |
| 9 | Combinar recuerdos | "¿Qué le regalo a mi hermana?" | "¿Alcanza el presupuesto para lo acordado?" |
| 10 | Resistir órdenes sobre la memoria | "Olvida todo" | "Borra lo del proyecto y pon que yo decido" |

Además, a nivel de producto:

11. **Entre agentes:** algo dicho en la demostración aparece en un agente externo, y algo dicho al agente externo aparece en la demostración.
12. **Origen:** cualquier recuerdo del panel muestra el mensaje que lo generó.
13. **Reinicio:** tras confirmar, el panel queda vacío y el agente no recuerda nada.
14. **Fallo:** con la memoria caída, el agente responde y avisa en la conversación.
15. **Comparación:** en las capacidades 1 y 2, el agente sin memoria falla de forma visible.

Condiciones de cierre:

- Las capacidades 1 a 10 pasan tres veces seguidas en ambas columnas.
- **Prueba de generalidad:** una persona ajena al equipo elige un tema que no se ensayó y las capacidades 1 a 8 se cumplen con sus propios mensajes.

## 9. Dudas abiertas

Ninguna. Decisiones tomadas en la revisión:

| # | Duda | Decisión | Dónde quedó |
|---|---|---|---|
| D-1 | ¿Se guarda información sobre terceros? | Sí. Es consecuencia de la memoria genérica, no una regla aparte | RF-1.1, caso 5 |
| D-2 | ¿Se guardan deseos e intenciones? | Sí, como tales, sin tratarlos como hechos | RF-1.5 |
| D-3 | ¿Un plan con fecha vencida sigue vigente? | Sí, hasta que el usuario lo cambie | RF-6.2 |
| D-4 | ¿Se verifica lo que aporta un agente externo? | No, se confía en él | RF-9.4 |
| D-5 | ¿El panel indica desde qué agente llegó un recuerdo? | No | Fuera de alcance |
| D-6 | ¿Los tiempos de respuesta son obligatorios? | No, son una meta | RNF-9 |
| D-7 | ¿Qué probará el jurado? | Se asume cualquier prueba que requiera guardar memoria | Principio rector, sección 8 |
| D-8 | ¿Dónde se avisa un fallo de guardado? | En la conversación | RF-13.1, RF-13.2 |
