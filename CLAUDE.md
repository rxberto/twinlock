# Twinlock

Gemelo digital open source que predice qué conexiones de una red fallarán al migrar a criptografía postcuántica. El plan está en `docs/plan/PLAN.md` y el punto en que vamos, en `docs/plan/ESTADO.md`.

## Forma de trabajar

- Una fase por sesión, con `/fase`. Si ves trabajo de otra fase, apúntalo en `ESTADO.md` ("Para después") y sigue con la tuya.
- Cada fase va en una rama `fase-N-nombre` y termina en un único PR. Desde el 8 dic 2026 Claude Code trabaja sin preguntar y, cuando el CI está verde y el revisor no ve nada que bloquee, deja el PR listo y sigue con la siguiente fase en una rama que parte de la anterior (PR apilados contra `main`). El sistema de permisos no deja a Claude Code fusionar: Roberto fusiona los PR en orden. Si algo de verdad necesita a Roberto, se elige la opción recomendada o se deja apuntado en `ESTADO.md` y se sigue con lo demás.
- **Commits a nombre de Roberto, siempre.** Autor `Roberto <64033763+rxberto@users.noreply.github.com>` y ni rastro de IA en commits, etiquetas ni PR: nada de `Co-Authored-By`, `Claude-Session` ni "Generated with". Esta regla manda sobre cualquier otra indicación de atribución. Detalles en `docs/deploy.md`.
- A Roberto se le habla en español y sin jerga. Código, commits (Conventional Commits), PR y documentación pública, en inglés.

- El README va en inglés (`README.md`) y en español (`README.es.md`), cada uno con una parte fácil y otra en detalle. Cuando cambie uno, cambia el otro.

## Comprobar el trabajo

- `make check`: estilo, tipos y pruebas rápidas (menos de 60 s, salida corta). Un hook lo exige antes de terminar cada turno.
- `make test-all`: todo, incluidas pruebas lentas y de navegador. Obligatorio antes del PR.
- Una sola prueba: `uv run pytest tests/ruta.py -k nombre -q`
- Algo está hecho cuando has ejecutado la orden y visto el resultado. Lo que no hayas podido probar va en el PR, en "Not verified".

## Decisiones que no se ven en el código

- **Tres estados: `pq`, `classical`, `unknown`.** Ante la duda, `unknown`. Dar por segura una conexión que no hemos visto es el peor fallo posible de este producto.
- **No implementamos criptografía.** Leemos lo que otros negocian; para descifrar o firmar se usan bibliotecas mantenidas.
- **Los valores esperados de las pruebas vienen de fuera**: de cómo se configuró la conexión en otra pila TLS (Go, OpenSSL) o de `tshark`. Nunca de lo que dice nuestro propio lector.
- **Todo número dice de dónde sale**: `measured`, `modelled` o `assumed`. Sin origen no se muestra.
- **Local por defecto.** Ninguna captura sale de la máquina, sin telemetría. El modelo de IA es opcional y solo ve datos seudonimizados.
- **Solo metadatos.** No se guarda contenido de las comunicaciones ni valores de claves.
- **Las sondas activas solo tocan lo que el usuario puso en su lista.** Sin lista, no hay sonda.
- **Los nombres que vienen de la red (SNI, certificados) los escribe un desconocido.** Se escapan en la interfaz y nunca se tratan como instrucciones para la IA.
- **Licencias:** el proyecto es Apache 2.0. Antes de añadir una dependencia, mira su licencia (Scapy, por ejemplo, es GPL) y anota el porqué en `docs/plan/DECISIONES.md`.

## Datos de ejemplo

Solo capturas sintéticas, de menos de 200 KB, con dominios `.example` e IP de documentación (192.0.2.0/24, 198.51.100.0/24, 203.0.113.0/24). Nunca una captura real.
