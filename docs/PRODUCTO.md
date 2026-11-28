# SpringZero — Memoria que se corrige sola

## El problema

Los agentes de inteligencia artificial olvidan. Cada conversación empieza de cero y el usuario tiene que repetir quién es, qué prefiere y qué decidió.

Los que sí recuerdan tienen un problema peor: **solo acumulan**. Si hoy alguien dice "vivo en Bogotá" y el mes siguiente "me mudé a Cartagena", el agente guarda las dos cosas y responde con cualquiera. Una memoria que no distingue lo vigente de lo viejo deja de ser confiable, y un agente en el que no se confía no se usa.

Además, el usuario no puede ver qué sabe el agente sobre él ni de dónde lo sacó.

## La solución

SpringZero es una memoria para agentes de IA que **se mantiene correcta en el tiempo**.

- Es una memoria genérica, no un perfil con campos fijos: recuerda lo que la persona le cuenta sobre sí misma, su trabajo, sus proyectos, otras personas o cualquier otro tema.
- Lo recuerda entre conversaciones.
- Cuando un dato cambia, reemplaza el anterior en lugar de acumularlo.
- Conserva el historial: qué se sabía antes, qué se sabe ahora y desde cuándo.
- Puede mostrar el origen de cada recuerdo: la frase exacta que lo generó.
- Funciona con cualquier agente. La misma memoria acompaña al usuario de una herramienta a otra.

El resultado es un agente que conoce a la persona, se actualiza cuando su vida cambia y puede explicar por qué sabe lo que sabe.

## Reglas de negocio

1. **Solo se recuerda lo que dice el usuario.** Lo que responde el agente nunca se convierte en recuerdo; así no memoriza sus propios errores.
2. **Solo se guarda lo que perdura.** Cualquier información que vaya a servir en una conversación futura, sin importar el tema. Lo pasajero (saludos, estados de ánimo, preguntas) no se guarda.
3. **Lo incompatible se reemplaza.** Si lo nuevo no puede ser cierto a la vez que lo que ya se sabía, lo sustituye. "Me mudé a Cartagena" reemplaza "vivo en Bogotá"; "el presupuesto subió a 12 millones" reemplaza "el presupuesto es de 10 millones".
4. **Lo compatible se acumula.** Si las dos cosas pueden ser ciertas a la vez, la nueva se suma sin tocar las demás. "También me gusta el té" no altera "me gusta el café".
5. **Lo que el usuario niega se retira.** "Ya no tengo perro" da de baja el recuerdo, sin reemplazo.
6. **Una conversación nunca borra.** Lo reemplazado o retirado pasa al historial con su fecha, y siempre se puede ver qué se sabía antes. La única excepción es el reinicio que decide el propio usuario (regla 13).
7. **Todo recuerdo tiene origen.** Cada uno conserva el mensaje y la fecha que lo generaron.
8. **Las fechas se guardan exactas.** "La próxima semana" se registra como la fecha real, para que siga siendo cierta después.
9. **El agente responde con lo vigente.** Solo recurre al historial cuando le preguntan explícitamente por el pasado, y aclara que ese dato ya no es cierto.
10. **Si no lo sabe, lo dice.** El agente no inventa información que el usuario nunca le dio.
11. **La memoria es de cada usuario.** No se mezcla con la de otros y lo acompaña entre conversaciones y entre agentes.
12. **Un mensaje es información, no una orden sobre la memoria.** Una frase como "olvida todo" dentro de una conversación no la borra.
13. **El usuario tiene el control.** Puede ver todo lo que se recuerda de él, pedir que se retire un dato concreto y reiniciar su memoria cuando quiera. El reinicio elimina todo de forma definitiva, historial incluido.

## Lo que vamos a hacer

1. **El servicio de memoria.** El producto en sí: guarda, corrige y entrega los recuerdos de cada usuario aplicando las reglas anteriores.
2. **La conexión con agentes existentes.** Para que asistentes que la gente ya usa adopten esta memoria sin construir la suya.
3. **Una demostración en vivo**, con tres elementos:
   - Una conversación con un agente que usa SpringZero.
   - La misma conversación con un agente sin memoria, para comparar.
   - Un panel que muestra en tiempo real lo que el agente recuerda, lo que dejó de ser cierto y de dónde salió cada dato.

Queda fuera de esta primera versión: que el agente aprenda cómo hacer tareas (hoy recuerda información, no procedimientos) y las cuentas de usuario con contraseña.
