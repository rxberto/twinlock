# Seguridad y privacidad: las preguntas de un responsable de seguridad

Primero la respuesta corta, después dónde comprobarla. [English](faq.md).

## ¿Qué sale de mi red?

**Nada, salvo que enciendas una de dos cosas.**

- Twinlock lee los archivos que le das (capturas, archivos de sonda, configuración) y solo escribe lo que pides (un informe, un CBOM, el archivo del gemelo). No hay telemetría, ni comprobación de actualizaciones, ni cuenta.
- La interfaz (`twinlock ui`, `twinlock demo`) se sirve desde 127.0.0.1 y no carga nada de internet: ni fuentes, ni scripts, ni imágenes, ni analítica. Una prueba de navegador cuenta cada petición de la página y falla si alguna va a otro sitio.
- **`twinlock probe`** abre conexiones TLS, pero solo con los servidores de una lista que escribes tú. Sin lista, no hace nada.
- **El chat** (`twinlock ask`, `twinlock ui --chat`) manda tu pregunta y las respuestas de las herramientas a la API de Anthropic con tu propia cuenta, después de cambiar cada máquina, dirección y nombre por un seudónimo. Puedes ver exactamente qué se enviará antes de enviarlo (`--preview`). Está apagado salvo que lo arranques, y se instala aparte (`twinlock[agent]`).

Compruébalo: [el modelo de amenazas](threat-model.md) (en inglés), `web/e2e/fixtures.ts` (el contador de peticiones), [el agente](../agent.md).

## ¿Descifra nuestro tráfico o guarda su contenido?

**No.** Lee el comienzo de cada conexión, el saludo, que viaja sin cifrar: qué intercambio de claves ofrece y elige cada lado, y la versión del protocolo. Nunca descifra lo que lleva la conexión ni guarda contenido de paquetes, claves o valores aleatorios. La única excepción la marcan las normas: QUIC oculta su primer paquete con claves que cualquiera puede sacar del propio paquete (RFC 9001), así que Twinlock abre ese paquete para leer el mismo saludo.

Una prueba genera todos los informes, CBOM, gemelos y JSON a partir de capturas y certificados cuyas claves y valores aleatorios conoce, y busca en la salida cualquier trozo de ellos, tal cual, en hexadecimal y en base64 (`tests/integration/test_no_key_material.py`).

## ¿Qué se guarda y dónde?

Un archivo SQLite (por defecto `twin.db`, en la carpeta desde la que lo ejecutas), que solo puede leer su dueño. Guarda metadatos: direcciones, puertos, nombres de servidor, el intercambio de claves y la versión vistos, datos de certificados (algoritmo, tamaño de clave, caducidad) y cuándo y en qué archivo se vio cada cosa. Se abre con cualquier herramienta de SQLite, y borrar el archivo lo borra todo. `twinlock demo` guarda su banco de ejemplo en una carpeta temporal que se borra al pararlo.

## ¿Cambia algo de nuestra red?

**No.** Propone; nunca cambia una configuración. Las herramientas que ofrece a la IA solo leen. La sonda solo hace saludos y los cierra, sin enviar datos de aplicación.

## ¿Quién puede llegar a la interfaz local?

Solo escucha en 127.0.0.1, así que otros ordenadores no pueden. Rechaza peticiones cuyo `Host` u `Origin` no sea esta máquina, lo que impide que una página web la lea a través de tu navegador (DNS rebinding, peticiones de otros sitios). No tiene contraseña: **otro programa u otro usuario del mismo ordenador puede leer el gemelo a través de ella mientras está abierta.** En un ordenador compartido, ábrela solo mientras la uses.

## ¿Con cuánto cuidado pregunta la sonda?

Solo contacta con los equipos de tu lista, rechaza redes mayores que /24 (IPv4) o /120 (IPv6), hace como mucho una conexión por segundo a cada equipo y ocho equipos a la vez, pone un tiempo máximo a cada conexión y lee como mucho 64 KB de una respuesta. `--dry-run` enseña el plan sin enviar nada. Úsala solo con servidores tuyos o con permiso por escrito.

## ¿Nos puede atacar una captura, un archivo o un nombre de servidor malintencionado?

De eso trata la mayoría de las pruebas. Los nombres que vienen de la red los escribe un desconocido, así que solo se enseñan como texto y escapados (terminal, HTML, Markdown, la interfaz), y la IA solo ve seudónimos. El lector tiene memorias acotadas y no hace recursión con lo que lee. Antes de la 1.0, un fuzzer metió entradas rotas por todas las puertas (capturas, archivos de sonda, todos los archivos de configuración, los lectores de protocolos, la API local) durante una hora, y corre 30 minutos cada semana; encontró tres fallos, todos arreglados y con una prueba para que no vuelvan; una última hora después no encontró nada en 788.000 entradas ([el registro](fuzzing.md), en inglés). Una captura de 1 GB con solo saludos (244.422 conexiones) se leyó en 18 segundos con 213 MB de memoria en un Apple M5; la prueba admite 10 minutos y 1 GB.

Compruébalo: [el modelo de amenazas](threat-model.md) une cada amenaza con su defensa y su prueba; `scripts/fuzz.py`.

## ¿Podemos fiarnos del propio paquete?

- **No tiene criptografía propia.** Cada algoritmo viene de bibliotecas mantenidas (OpenSSL, a través de Python y de `cryptography`). La criptografía que usa Twinlock está en [su propio CBOM](twinlock.cbom.json), y una prueba falla si el código usa algo que la lista no nombra.
- **Versiones firmadas.** Los archivos de cada versión van firmados con Sigstore y llevan su procedencia; llegan a PyPI con Trusted Publishing (sin ninguna contraseña guardada); la imagen de contenedor lleva su procedencia y su SBOM. [Cómo comprobarlo](../deploy.md#checking-a-release) (en inglés).
- **Dependencias.** Cada versión lleva un SBOM; en cada cambio se buscan vulnerabilidades conocidas (pip-audit y npm audit) y cada acción de GitHub está fijada a un commit. Puntuación: [OpenSSF Scorecard](https://scorecard.dev/viewer/?uri=github.com/rxberto/twinlock).
- **Código.** CodeQL en cada cambio, tipos estrictos y una revisión independiente de cada fase contra sus criterios. Para avisar de una vulnerabilidad en privado: [SECURITY.md](../../SECURITY.md).

## ¿Hasta qué punto es seguro un veredicto?

Una conexión solo se llama postcuántica después de ver la respuesta del servidor; si falta algo dice "no se sabe", nunca "segura". Cada tipo de saludo es una captura de prueba hecha por una implementación real (`crypto/tls` y `x/crypto/ssh` de Go, quic-go), contrastada con Wireshark. Las cifras del simulador son de un modelo y lo dicen; cada dato dice si es medido, calculado o supuesto.

## ¿Certifica el cumplimiento?

**No.** El informe sigue los campos de la hoja de ruta postcuántica del CCN y el CBOM sigue CycloneDX 1.6, pero Twinlock no certifica nada, y cada informe lo dice. Lo que no puede saber, como cuánto valen tus datos, lo deja para que lo completes tú.

## ¿Qué no se ha comprobado?

- Todavía no hay una auditoría de seguridad externa. Si vas a tomar decisiones importantes con Twinlock, merece la pena una auditoría independiente, y la apoyaremos con gusto.
- Las partes de QUIC y DTLS del simulador no se han contrastado en el laboratorio; solo TLS sobre TCP.
- El chat con IA puede equivocarse aunque todas las cifras sean correctas.

La lista completa: el apartado Límites del [README](../../README.es.md#límites).
