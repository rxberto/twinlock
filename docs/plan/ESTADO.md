# Estado

Estados posibles: pendiente, en curso, en revisión, hecha.

| Fase | Nombre | Public name | Estado | Versión |
|---|---|---|---|---|
| 1 | Cimientos | Foundations | en revisión | 0.1.0 |
| 2 | Sensor | Sensor | en revisión | 0.2.0 |
| 3 | Inventario | Inventory | en revisión | 0.3.0 |
| 4 | Gemelo | Twin | pendiente | 0.4.0 |
| 5 | Interfaz | Interface | pendiente | 0.5.0 |
| 6 | Simulador | Simulator | pendiente | 0.6.0 |
| 7 | Satélites y cuántica | Satellites and quantum | pendiente | 0.7.0 |
| 8 | Aprendizaje y agente | Learning and agent | pendiente | 0.8.0 |
| 9 | Lanzamiento | Launch | pendiente | 1.0.0 |

## Avisos para la próxima sesión

- Commits siempre como `Roberto <64033763+rxberto@users.noreply.github.com>`, sin rastro de IA (`docs/deploy.md`).
- Esta sesión en la nube no puede cambiar ajustes del repo: Roberto ejecuta `scripts/configure_github.sh` una vez en su Mac y sube la imagen social a mano.
- `scripts/repo_status.py` corre con el `python3` del sistema: debe seguir funcionando en Python 3.9.
- IANA no es accesible desde la nube; los códigos de grupo se contrastan con Go y con el CI.
- Fusionar en `main` sigue bloqueado para Claude Code por el sistema de permisos (`gh pr merge` está en la lista `deny` de `.claude/settings.json` y el clasificador rechaza el equivalente por la API). Roberto fusiona los PR en orden.

## Para después

- Roberto: contrastar los campos del informe con la versión vigente de la hoja de ruta del CCN y la guía CCN-TEC 009 (desde la nube ccn.cni.es no responde; decisión 29).
- Informe en inglés (`--lang en`): ahora solo hay español.
- Sondas para SSH (algoritmos del servidor) y QUIC; hoy solo TLS sobre TCP.
- Sondear todas las direcciones de un nombre (balanceo por DNS); hoy solo la primera.
- Cambiar el Go de los ejecutores por `actions/setup-go` fijado por SHA cuando se pueda consultar ese repositorio (decisión 31).

- Roberto: elegir un correo de contacto para el código de conducta (ahora apunta a su perfil de GitHub).
- Dependabot no actualiza la versión de uv fijada en `ci.yml` (`version: "0.11.32"`): subirla a mano de vez en cuando.
- QUIC: leer las alertas de CONNECTION_CLOSE en paquetes Initial (para `failed`), el tamaño del ClientHello en datagramas, y decidir los papeles cuando falta el primer Initial del cliente (ahora el cliente puede salir como servidor, con veredicto `unknown`).
- Rendimiento con muchas conexiones abiertas en segmentos pequeños: el revisor midió 11 s y 219 MB con 100 MB (dentro del límite de 300 MB, pero cerca).
