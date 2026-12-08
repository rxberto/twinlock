# Twinlock, Zeek y tshark con las mismas capturas

Una comparación que puedes repetir con una orden (`make compare`, necesita Docker). [English](README.md). La tabla completa: [results.md](results.md) (en inglés).

## Lee esto primero

- **Las capturas son las pruebas del propio Twinlock.** Se hicieron para probar Twinlock, y cada caso en el que alguna vez se equivocó se añadió, así que acertarlas todas dice que pasa sus propias pruebas, no que sea mejor en todo. Trae capturas tuyas: el script lee cualquier carpeta de escenarios con el mismo formato.
- **Zeek y tshark no son herramientas postcuánticas.** Leen saludos, y muy bien; no dan un veredicto. Para comparar, una regla, la misma para los dos y escrita en [`scripts/compare.py`](../../scripts/compare.py), convierte lo que registran en uno: el grupo que eligió el servidor es postcuántico o no; un servidor que respondió con TLS 1.2 o anterior es clásico; lo demás, no se sabe. Una persona que lea lo que sacan podría hacerlo mejor que la regla en algunos casos.
- **Hacen mucho que Twinlock no hace**: Zeek vigila tráfico en directo a gran escala y registra decenas de protocolos; tshark descifra casi cualquier protocolo que exista. Twinlock solo lee archivos.

## Las capturas

74 capturas hechas por implementaciones reales (`crypto/tls` y `x/crypto/ssh` de Go, quic-go), cada una con la respuesta que debe recibir escrita al lado a partir de cómo se configuró la conexión, nunca a partir de ninguna de las tres herramientas. 40 son conversaciones completas (45 conexiones): TLS 1.2 y 1.3, HelloRetryRequest, reanudación, ECH, saludos fallidos, SSH, QUIC, ocho capas de enlace, TCP desordenado, duplicado, que da la vuelta y reutilizado. Las otras 34 (46 conexiones) son las mismas conversaciones sin los paquetes del servidor o sin el comienzo: lo que sale al capturar en el sitio equivocado, donde la única respuesta correcta es "no se sabe".

## Resultados

| Herramienta | Aciertos, completas | Aciertos, cortadas | Dijo postcuántica sin serlo |
|---|---|---|---|
| Twinlock 1.0.0 | 45 de 45 | 46 de 46 | 0 |
| Zeek 9.0.2 | 41 de 45 | 46 de 46 | 0 |
| tshark 4.4.19 | 37 de 45 | 46 de 46 | 1 |

En qué se diferencian:

- **Las tres leen bien el intercambio de claves siempre que descifran el saludo.** Cada nombre de grupo que registran Zeek y tshark coincide con el esperado, también los postcuánticos (`X25519MLKEM768`, `SecP256r1MLKEM768`, `mlkem768x25519-sha256`).
- **Ninguna llama postcuántica a una captura cortada.** En las 34 capturas sin la respuesta del servidor o sin el comienzo, las tres acaban en "no se sabe".
- **Zeek** no registra nada con el tipo de enlace de loopback de OpenBSD ni con una captura que empieza en la respuesta del servidor, y dos veces se pierde la segunda de dos conexiones en los mismos puertos cuyo comienzo solo se capturó a medias. Calla en vez de equivocarse: 4 "no se sabe" donde se podía saber.
- **tshark** no tiene un campo con el intercambio de claves que eligió un servidor SSH (enseña las dos listas y elegir se deja al lector), así que la regla da "no se sabe" en las 4 capturas de SSH. Con dos conexiones en los mismos puertos cuyo comienzo se capturó a medias ve un solo flujo, y la regla da a la primera conexión la respuesta de la segunda: una vez, "postcuántica" para una conexión que nunca recibió respuesta, y otra, "clásica". Es justo el error que Twinlock está hecho para evitar; una persona que leyera los paquetes en tshark podría verlo.

## Qué no cubre la comparación

- Lo que solo hace Twinlock, que aquí no tiene con qué compararse: quién frena cada conexión, preguntar a los servidores (`twinlock probe`), el gemelo, el simulador y el plan.
- El tráfico en directo y las capturas muy grandes, donde Zeek está hecho para brillar.
- Preguntar a servidores, frente a herramientas como testssl.sh o sslyze. Hace falta montar servidores con configuraciones conocidas en contenedores, y queda para más adelante.

## Repetirlo

```bash
make compare
```

Usa la imagen oficial de Zeek y una imagen de tshark construida sobre Debian, las dos fijadas por su huella, sin red, sobre `tests/scenarios/data`, y escribe [results.md](results.md).
