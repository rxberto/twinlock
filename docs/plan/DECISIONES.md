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

**16. `cryptography` (Apache 2.0 / BSD) para QUIC y Hypothesis (MPL 2.0, solo en desarrollo) para las pruebas con datos al azar.** Descifrar los paquetes Initial de QUIC necesita AES-GCM, AES-ECB y HKDF: los pone `cryptography`; Twinlock solo arma las entradas. Las claves se comprueban con los vectores oficiales del RFC 9001 y del RFC 9369. MPL 2.0 solo obliga a publicar cambios hechos a Hypothesis, y no se distribuye con Twinlock.

**17. El generador de capturas está en Go (`tools/fixtures`).** Usa `crypto/tls` de Go 1.26, `golang.org/x/crypto/ssh` (BSD) y `quic-go` (MIT) sobre sockets locales, graba los bytes de cada lado y los envuelve en paquetes con direcciones de documentación. El resultado esperado sale de la configuración y del `tls.ConnectionState` de Go, nunca de nuestro lector. Go solo hace falta para rehacer las capturas; las capturas van en el repo.

**18. Códigos de grupo contrastados con Go, Wireshark y, en el CI, con IANA.** Desde la sesión en la nube no se llega a iana.org. Los códigos se comprobaron con el código fuente de Go 1.26 (X25519MLKEM768 = 4588, SecP256r1MLKEM768 = 4587, SecP384r1MLKEM1024 = 4589) y `tools/check_iana.py` los compara con el registro vivo de IANA en cada CI. El `tshark` de Ubuntu 24.04 (Wireshark 4.2) es anterior a ML-KEM: se comparan códigos numéricos, no nombres. El primer CI contra IANA encontró cuatro híbridos registrados después de los borradores (0x11E9 SecP256r1MLKEM512, 0x11EA MLKEM512X25519, 0x11EE curveSM2MLKEM768, 0x11EF MLKEM1024X448); se añadieron con IANA como fuente, que es justo para lo que sirve esa comprobación. El `tshark` de Ubuntu reciente no puede abrir archivos en la carpeta del CI por su perfil de AppArmor: la prueba le pasa la captura por la entrada estándar.

**19. Un motivo más: `partial`.** Si el servidor eligió un grupo clásico pero no vimos el ClientHello (captura empezada a medias), la conexión es `classical` seguro, pero no sabemos si fue culpa del cliente o del servidor. En vez de adivinar, se usa `partial`. En SSH, si vemos la respuesta del servidor pero no la oferta del cliente, es `unknown` + `partial`: sin la lista del cliente no se sabe qué se negoció.

**20. Reanudación en TLS 1.3.** Si el servidor acepta la sesión anterior y además manda un `key_share` (el modo `psk_dhe_ke`, el habitual), hay un intercambio de claves nuevo y se juzga por ese grupo, con `resumed: true`. Sin `key_share` (`psk_ke`) no hay intercambio nuevo y sale `unknown` + `resumed`. En TLS 1.2 la reanudación sigue siendo `classical` + `old_protocol`.

**21. Rendimiento sin trucos.** Lector en Python puro, archivo leído paquete a paquete y como mucho 64 KB por sentido de cada conexión. Una captura sintética de 100 MB se lee en 1,3 s con 32 MB de memoria en la máquina de desarrollo. Si con capturas reales no llega, se reescribe solo el lector (decisión 1).

**22. Estructura: `core` y `adapters`.** Propuesta de Roberto, mejorada: todo dentro de `src/twinlock/` (estándar de los paquetes de Python), `core` con las reglas (registro de algoritmos, datos del saludo, veredicto) sin leer archivos ni red, y `adapters` con lo que toca el exterior (capturas, analizadores de protocolos, informe). Una prueba (`tests/unit/test_architecture.py`) impide que `core` importe otra cosa. Las pruebas se separan en `unit`, `integration` y `scenarios` (captura + JSON esperado + frase de por qué, sin código nuevo por escenario). No se crean carpetas vacías para fases futuras: cada pieza nace en su fase y `docs/architecture` dice cuál.

**23. Conexiones que fallan.** Si el servidor contesta con una alerta en claro antes de cualquier ServerHello final, el veredicto es `unknown` + `failed` con el nombre IANA de la alerta. No es un cuarto estado: no se acordó ningún intercambio. Con una pista `pq_only` si el cliente solo ofreció grupos postcuánticos. Las alertas de QUIC (en tramas CONNECTION_CLOSE) quedan para después.

**24. Tamaño del ClientHello.** Para TLS sobre TCP se guarda el tamaño del primer ClientHello y cuántos segmentos lo llevaron. Si no hubo respuesta y ocupó más de uno, pista `large_hello`: es el fallo típico de esta migración (equipos que suponen que el saludo cabe en un paquete). Es una pista, no un veredicto. Lo esperado sale de los bytes que escribió Go y de cómo los cortó el generador.

**25. Hallazgos de la revisión de la fase 2.** Sin el saludo TCP no se juzga SSH (los dos lados mandan lo mismo) ni TLS si solo habló un lado; un SYN-ACK que no encaja abre conexión nueva y da el número inicial del cliente; un grupo que el cliente no ofreció da `unknown` + `invalid`; en SSH manda el orden del cliente, así que la culpa es del servidor solo si no tenía ninguno de los métodos postcuánticos ofrecidos; el banner SSH se escapa. Cada caso tiene prueba.

**26. Segunda revisión de la fase 2.** Un SYN-ACK cuyo ack no corresponde al SYN visto abre conexión nueva. La pista `large_hello` exige pruebas en la captura: el servidor no mandó nada, no confirmó (ACK) el final del ClientHello y el cliente lo reenvió o cerró; el generador ahora construye la pérdida de verdad y pone la pista porque sabe lo que hizo. En TLS 1.3 el grupo elegido tiene que estar entre las claves enviadas (`key_share`), si no, `invalid`. Los valores GREASE no cuentan. Como mucho 50.000 conexiones abiertas a la vez: un escaneo de puertos de 100 MB se lee en ~10 s sin pasar de 300 MB.

**27. Sondas con permiso (fase 3).** `twinlock probe` solo contacta lo que está en un archivo TOML de objetivos; sin archivo no arranca, rechaza redes mayores que /24 (IPv4) o /120 (IPv6) y un `--only` fuera de la lista. Como mucho una conexión por segundo y objetivo, ocho objetivos a la vez, y `--dry-run` enseña el plan sin enviar nada. Para no implementar criptografía, el ClientHello anuncia grupos sin mandar ninguna clave: el servidor contesta con un HelloRetryRequest que dice cuál prefiere (en TLS 1.2, la curva va en el ServerKeyExchange). Cada objetivo se pregunta dos veces por defecto (`--repeat`): si un balanceador contesta distinto, sale `classical` + `mixed` y se guardan todas las respuestas. La cadena de certificados se lee con el módulo `ssl` de Python (sin verificar: la describimos, no confiamos en ella) y se interpreta con `cryptography`; un algoritmo que no conocemos sale `unknown`. Límite conocido: si el servidor solo acepta un grupo postcuántico que el `ssl` de Python no ofrece, no se puede leer la cadena (el resto del resultado sí).

**28. CycloneDX 1.6 con `cyclonedx-python-lib` (Apache 2.0).** Sus dependencias son permisivas: `packageurl-python` (MIT), `py-serializable` (Apache 2.0), `sortedcontainers` (Apache 2.0), `license-expression` (Apache 2.0), `boolean.py` (BSD-2), `defusedxml` (PSF). Para validar en las pruebas se usa su extra `json-validation`, solo en desarrollo (incluye `fqdn`, MPL 2.0, que no se distribuye). Lo que CycloneDX no sabe decir (qué se negoció entre dos máquinas, de dónde sale cada número) va en `properties` con prefijo `twinlock:`. El nivel de seguridad cuántica de NIST sale de FIPS 203, 204 y 205.

**29. Informe en español.** La fase pedía consultar la hoja de ruta del CCN y la guía CCN-TEC 009 en ccn.cni.es, pero desde la sesión en la nube la web no responde (el proxy devuelve 403) y la búsqueda no encontró el texto original. Los campos salen de la lista del archivo de fase (tipo de activo, localización, valor de los datos, clasificación, algoritmos y fortaleza, versiones de protocolo, mapa de dependencias); Roberto debería contrastarlos con el documento vigente. El informe no cita plazos ni dice que certifique nada. La urgencia es una regla elegida (clásico primero, porque lo que se graba hoy podrá descifrarse mañana; luego lo que falla; luego lo desconocido) y se marca como `asumido`; los niveles NIST también se marcan como asumidos porque vienen de la norma, no de la red. El HTML no lleva scripts ni recursos externos y una CSP los prohíbe; los nombres de la red pasan a ASCII imprimible y se escapan para HTML o Markdown. Los archivos se crean legibles solo por su dueño (0600).

**30. Prueba de que no se filtran claves.** Cada salida (tabla y JSON del escaneo, JSON de la sonda, informe HTML y Markdown, CBOM) se busca contra todos los trozos de 16 bytes con aspecto aleatorio de la captura de la que sale (claves, aleatorios, registros cifrados), en bruto, en hex y en base64, y además se rechaza cualquier tira larga en hex o base64. Contra los servidores de prueba de Go se busca el certificado entero (clave pública y firma incluidas).

**31. Go en el CI sin `actions/setup-go`.** Desde la sesión en la nube no se puede consultar el repositorio de esa acción para fijarla por SHA. El ejecutor de Ubuntu de GitHub ya trae Go (el de macOS no, así que allí esas pruebas se saltan); con `GOTOOLCHAIN=auto` descarga la versión exacta que pide `go.mod` y la comprueba con la base de sumas de Go. En Ubuntu, `TWINLOCK_REQUIRE_GO=1` hace que falte Go sea un fallo, no un salto.
