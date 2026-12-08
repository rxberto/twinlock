# Decisiones

Una entrada por decisión que no se deduzca del código: qué se decidió, por qué y qué se descartó. Las nuevas, al final.

**1. Python 3.12 o superior y TypeScript para la interfaz.** Un solo lenguaje cubre sensor, gemelo, simulador, satélites, aprendizaje y agente. Se descartó Go o Rust para el sensor: más rápidos, pero obligan a mantener tres lenguajes. Si en la fase 9 el rendimiento no llega, se reescribe solo el lector.

**2. Lector de capturas propio.** Scapy es GPL y lento, y `tshark` obligaría a instalar Wireshark. `tshark` se usa solo en las pruebas, como segunda opinión.

**3. SQLite, sin servidor de base de datos.** El gemelo cabe en un archivo y el usuario no instala nada.

**4. El sensor es pasivo y las sondas van aparte.** En TLS 1.3 el certificado viaja cifrado: mirando el tráfico se ve el intercambio de claves, no la firma. Para las firmas hace falta preguntar al servidor (fase 3), con permiso.

**5. Licencia Apache 2.0.** Las empresas grandes la aceptan sin pelea legal y protege frente a patentes. Se descartó AGPL porque muchas la prohíben.

**6. Roberto fusiona los PR.** Es el control humano entre fases y se hace desde el móvil. Claude Code no fusiona. *Matizada por la 14: Claude Code ya no espera a la fusión para seguir.*

**7. El agente propone y no toca nada.** Solo lectura, sin ejecutar cambios en redes ajenas. Los números los calcula el motor, no el modelo de lenguaje.

**8. argparse para la orden `twinlock`, sin Typer.** Con dos opciones no compensa una dependencia más. Si la interfaz de órdenes crece (fase 2 en adelante), se puede cambiar a Typer (MIT) sin tocar el resto.

**9. Herramientas de desarrollo: ruff, mypy y pytest (las tres MIT), gestionadas con uv (MIT/Apache 2.0) y empaquetado con hatchling (MIT).** Ninguna llega al usuario: no hay dependencias en tiempo de ejecución. El CI usa Python 3.12 (la mínima admitida) y en local se usa la más reciente que haya, así se cubren los dos extremos sin una matriz más grande.

**10. Commits siempre a nombre de Roberto y sin rastro de IA.** Lo pidió Roberto el 8 de diciembre de 2026. Se usa su dirección privada de GitHub (`64033763+rxberto@users.noreply.github.com`) para no publicar su correo. Detalles en `docs/deploy.md`.

**11. Roberto pidió trabajar siempre directamente en `main` (8 de diciembre de 2026). Se queda en rama y PR por fase.** El sistema de permisos de Claude Code no deja quitar el hook que protege `main` ni tocar `.claude/settings.json`. Con la 14, el resultado es casi el mismo, y además cada cambio pasa por el CI antes de llegar a `main`.

**12. README bilingüe.** `README.md` en inglés y `README.es.md` en español, cada uno con "en palabras sencillas" y "en detalle". `scripts/repo_status.py` mantiene la tabla de estado en los dos.

**13. Las fuentes de las cifras del README son las normas, no artículos.** Tamaños de ML-DSA-65 y ML-KEM-768 sacados de FIPS 204 y FIPS 203; los de ECDSA P-256 y X25519, de su codificación (DER, como máximo 72 bytes; 32 bytes).

**14. Claude Code lleva los PR y no espera entre fases (8 de diciembre de 2026).** Roberto lo delegó: Claude Code hace los commits y los push a nombre de Roberto, abre los PR, los deja en verde con el revisor independiente y sigue con la siguiente fase sin esperar. Fusionar sí lo bloquea el sistema de permisos de Claude Code, así que cada fase nueva parte de la rama de la anterior y su PR va contra `main`: al fusionar uno, el siguiente muestra solo su fase. Roberto fusiona en orden y publica la versión (o se la pide a Claude Code en una sesión posterior).

**15. OpenSSF Scorecard.** Mide cada semana las buenas prácticas de seguridad del repo (acciones fijadas, permisos, revisión de código, dependencias) y da una insignia pública. Es la referencia del sector; no añade nada al programa que instala el usuario.
