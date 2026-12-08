# Fase 4. Gemelo

**Objetivo:** que Twinlock recuerde la red: qué hay, quién habla con quién, qué ha cambiado y qué depende de qué.
**Roberto verá:** `twinlock twin` con un banco de ejemplo de unas 200 máquinas, y qué cambió de un mes a otro.

## Qué construir

1. **Modelo**: máquina, servicio, enlace, observación (con fecha y fuente), dato criptográfico y perfil de enlace (fibra, 4G, satélite...). SQLite con migraciones numeradas.
2. **Identidad**: la misma máquina vista por IP y por nombre es una sola; el usuario corrige con un archivo de alias.
3. **Olvido**: lo que no se ve en un plazo configurable pasa a "inactivo" y deja de contar. Un gemelo que solo crece acaba mintiendo.
4. **Preguntas**: qué depende de este servicio, qué cambió entre dos fechas y qué cambiar primero.
5. **Prioridad explicable**: puntuación a partir de cuánto tiempo deben seguir secretos los datos, lo expuesto que está el enlace y lo difícil que es cambiarlo. Pesos en un archivo que el usuario puede tocar; cada puntuación enseña su cuenta.
6. **Banco de ejemplo**: generador con semilla fija (oficinas, sucursales, cajeros por 4G y por satélite, proveedores). Es el escenario de todas las fases siguientes; nombres `.example`.
7. **API local** con FastAPI, solo en 127.0.0.1, con contrato OpenAPI del que saldrán los tipos de la interfaz.

## Criterios de aceptación

- [ ] Importar dos veces lo mismo no cambia nada.
- [ ] Dos importaciones con cambios conocidos dan exactamente esas diferencias.
- [ ] Una máquina que deja de verse caduca, y reaparece con su historia si vuelve.
- [ ] Con 10.000 enlaces, cada pregunta responde en menos de 200 ms.
- [ ] La API no escucha fuera de la máquina, rechaza peticiones con un `Host` ajeno y no permite orígenes externos.
- [ ] Abrir con esta versión un gemelo creado por una migración anterior funciona sin perder datos.

## Cuidado con

- Muchas máquinas detrás de una sola IP (NAT): no fundirlas en una sin avisar.

## Fuera de esta fase

Interfaz gráfica y predicciones.
