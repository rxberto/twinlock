---
name: fase
description: Hace la siguiente fase del plan de Twinlock de principio a fin y la deja en un PR.
argument-hint: "[número de fase]"
disable-model-invocation: true
---

# Hacer una fase

Fase pedida (vacío = la siguiente según el estado): $ARGUMENTS

Estado del proyecto:

!`cat docs/plan/ESTADO.md`

Git:

!`git status -sb 2>/dev/null | head -15 || true`

## 1. Situarte

- Si hay un PR de la fase anterior sin fusionar (`gh pr list`), díselo a Roberto y para.
- Si hay una fase "en curso" con su rama, retómala donde quedó.
- Si la anterior ya está fusionada: ponte en `main`, actualiza, y publica su versión (apartado "Publicar versión" de `repo.md`, en la carpeta de esta skill).
- Lee el archivo de tu fase en `docs/plan/fases/` y `docs/plan/DECISIONES.md`. Con eso basta; no leas las otras fases.

## 2. Planear

Escribe una lista de tareas en rebanadas que funcionen de punta a punta, y junto a cada criterio de aceptación cómo vas a demostrarlo. Empieza sin pedir permiso. Para solo si el archivo de la fase choca con la realidad (algo imposible, una dependencia que ya no existe, una decisión cara de deshacer): explica el problema, propón una salida y espera.

Los datos que cambian con el tiempo (versiones, códigos de protocolo, normas) compruébalos en su fuente oficial antes de usarlos; los de este plan son de diciembre de 2026.

## 3. Construir

- Rama `fase-N-nombre`. En `ESTADO.md`, la fase pasa a "en curso".
- En todo lo que lea datos o calcule números, primero la prueba.
- Un commit por rebanada, con `make check` en verde.
- Si algo se resiste tras tres intentos, cambia de enfoque y anota en `DECISIONES.md` qué no funcionó.

## 4. Comprobar

Ejecuta `make test-all` y, uno por uno, los criterios de aceptación. Usa el producto como lo usaría Roberto. Guarda las órdenes y sus resultados para el PR.

## 5. Revisar

Pide al agente `revisor` que revise la rama contra el archivo de la fase. Arregla lo que bloquea y lo que conviene y sea barato. Segunda revisión solo si hubo algo que bloqueaba.

## 6. Poner guapo el repo

Sigue `repo.md`, en la carpeta de esta skill.

## 7. Entregar

- `ESTADO.md`: fase "en revisión", avisos para la próxima sesión en 5 líneas como máximo.
- Push y `gh pr create` con la plantilla. Espera a que el CI esté verde (`gh pr checks --watch`) y arregla lo que falle.
- Cierra con un mensaje corto a Roberto: qué puede hacer ahora que antes no, cómo probarlo en 5 minutos, el enlace al PR, y: "Si te convence, fusiona el PR, escribe /clear y luego /fase".
- Para ahí. No empieces la siguiente fase.
