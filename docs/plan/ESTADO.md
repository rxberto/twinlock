# Estado

Estados posibles: pendiente, en curso, en revisión, hecha.

| Fase | Nombre | Public name | Estado | Versión |
|---|---|---|---|---|
| 1 | Cimientos | Foundations | en revisión | 0.1.0 |
| 2 | Sensor | Sensor | pendiente | 0.2.0 |
| 3 | Inventario | Inventory | pendiente | 0.3.0 |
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

## Para después

- Roberto: elegir un correo de contacto para el código de conducta (ahora apunta a su perfil de GitHub).
- Dependabot no actualiza la versión de uv fijada en `ci.yml` (`version: "0.11.32"`): subirla a mano de vez en cuando.
