# Plan de Twinlock

## Qué es

Las empresas tienen que cambiar el cifrado de sus redes por uno que resista a los ordenadores cuánticos. No saben dónde lo usan, y el nuevo pesa mucho más: en enlaces lentos puede tirar conexiones. Twinlock hace una copia de la red, prueba el cambio en la copia y avisa de qué se va a romper.

```mermaid
flowchart LR
  A[Captura de red] --> B[Sensor]
  P[Sondas con permiso] --> B
  B --> C[Inventario]
  C --> D[Gemelo]
  D --> E[Simulador]
  S[Enlaces: fibra, 4G, satélite] --> E
  E --> F[Plan de migración]
  D --> U[Interfaz]
  F --> U
  F --> G[Agente de IA]
```

## Las 9 fases

| Fase | Al terminar se puede... | Versión | Modelo y esfuerzo | Fecha orientativa |
|---|---|---|---|---|
| 1. Cimientos | ver un repo público, bonito y con pruebas automáticas | 0.1 | Sonnet, medium | 13 dic 2026 |
| 2. Sensor | abrir una captura y saber qué conexiones son postcuánticas | 0.2 | Opus, high | 10 ene 2027 |
| 3. Inventario | sacar el inventario que piden las guías, en formato estándar | 0.3 | Opus, medium | 31 ene |
| 4. Gemelo | guardar la red, ver qué cambió y qué depende de qué | 0.4 | Opus, medium | 14 feb |
| 5. Interfaz | ver el mapa en el navegador, con demo pública | 0.5 | Opus, medium | 28 feb |
| 6. Simulador | preguntar "¿y si cambio el cifrado?" y ver qué se rompe | 0.6 | Opus, high | 28 mar |
| 7. Satélites y cuántica | simular enlaces por satélite y enlaces cuánticos | 0.7 | Opus, high | 18 abr |
| 8. Aprendizaje y agente | pedir un plan de migración y preguntar por qué | 0.8 | Opus, high | 9 may |
| 9. Lanzamiento | instalarlo con una orden y enseñarlo al mundo | 1.0 | Opus, high | 30 may |

La meta de mayo no es casual: la hoja de ruta del CCN marca el 31 de mayo de 2027 para tener el inventario inicial. A partir de la fase 3 ya hay algo útil que enseñar; si el tiempo aprieta, se lanza con las fases 1 a 5 y el resto sigue después.

## Cómo se pasa de fase

1. Claude Code hace la fase entera con `/fase` y abre un PR.
2. El CI está verde y un revisor independiente no encuentra nada que bloquee.
3. Roberto lo prueba 5 minutos y fusiona el PR.
4. `/clear` y `/fase`: la siguiente empieza con la memoria limpia.

Si un criterio de aceptación no se cumple, la fase no se entrega: se arregla o se cambia el criterio con el visto bueno de Roberto y su motivo en `DECISIONES.md`.

## Cómo se gastan pocos tokens

- **Una sesión por fase.** Cada mensaje vuelve a enviar toda la conversación; empezar de cero con `/clear` es lo que más ahorra.
- **Cada cosa se lee cuando toca.** `CLAUDE.md` es corto; el archivo de la fase y las normas del repo se cargan solo al usarlos.
- **Salidas cortas.** `make check` calla si todo va bien. Capturas, dependencias y archivos de bloqueo no se pueden leer por error.
- **Nada de equipos de agentes.** Un solo revisor al final de cada fase.
- **Sonnet para lo rutinario, Opus para lo difícil**, según la tabla. Se cambia con `/model` y `/effort` antes de `/fase`. En `/usage` se ve qué gasta más.

## Qué no es Twinlock

- No rompe cifrados ni lee el contenido de las comunicaciones.
- No escucha redes ni satélites de terceros. Solo la red propia o con permiso por escrito.
- No certifica el cumplimiento de ninguna norma.
- No cambia nada en la red: propone.

## Riesgos que hay que vigilar

| Riesgo | Señal de alarma | Qué hacemos |
|---|---|---|
| Dar por segura una conexión que no lo es | cualquier `pq` sin respuesta del servidor | pruebas dedicadas en la fase 2 y en cada revisión |
| El simulador inventa | error mayor del 15 % frente al laboratorio | se publica el error y se marca la cifra como supuesta |
| El aprendizaje automático no aporta | no mejora a la fórmula | se descarta y se cuenta; no se finge |
| Nadie lo usa | 0 personas ajenas probándolo tras la fase 5 | parar y hablar con 5 responsables de redes antes de seguir |
| Come demasiado tiempo | dos semanas seguidas por encima de 4 h | se congela la fase; el estado queda guardado |
