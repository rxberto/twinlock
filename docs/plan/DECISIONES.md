# Decisiones

Una entrada por decisión que no se deduzca del código: qué se decidió, por qué y qué se descartó. Las nuevas, al final.

**1. Python 3.12 o superior y TypeScript para la interfaz.** Un solo lenguaje cubre sensor, gemelo, simulador, satélites, aprendizaje y agente. Se descartó Go o Rust para el sensor: más rápidos, pero obligan a mantener tres lenguajes. Si en la fase 9 el rendimiento no llega, se reescribe solo el lector.

**2. Lector de capturas propio.** Scapy es GPL y lento, y `tshark` obligaría a instalar Wireshark. `tshark` se usa solo en las pruebas, como segunda opinión.

**3. SQLite, sin servidor de base de datos.** El gemelo cabe en un archivo y el usuario no instala nada.

**4. El sensor es pasivo y las sondas van aparte.** En TLS 1.3 el certificado viaja cifrado: mirando el tráfico se ve el intercambio de claves, no la firma. Para las firmas hace falta preguntar al servidor (fase 3), con permiso.

**5. Licencia Apache 2.0.** Las empresas grandes la aceptan sin pelea legal y protege frente a patentes. Se descartó AGPL porque muchas la prohíben.

**6. Roberto fusiona los PR.** Es el control humano entre fases y se hace desde el móvil. Claude Code no fusiona.

**7. El agente propone y no toca nada.** Solo lectura, sin ejecutar cambios en redes ajenas. Los números los calcula el motor, no el modelo de lenguaje.
