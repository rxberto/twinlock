# Fase 2. Sensor

**Objetivo:** abrir una captura de red y decir, sin equivocarse, qué intercambio de claves negoció cada conexión y quién frena el cambio.
**Roberto verá:** `twinlock scan captura.pcapng` sobre el tráfico de su propio Mac, con una tabla clara.

## Qué construir

1. **Lector de capturas** propio, sin dependencias: pcap (micro y nanosegundos, los dos órdenes de bytes) y pcapng. Enlaces Ethernet con VLAN, IP directa, bucle local de macOS y Linux "cooked" (SLL y SLL2). IPv4 e IPv6.
2. **Reensamblado TCP** por conexión: desorden, repeticiones, huecos, vuelta a cero del contador, puertos reutilizados y capturas que empiezan a medias. Guarda solo los primeros 64 KB por sentido: el saludo cabe de sobra.
3. **TLS**: ClientHello y ServerHello. El grupo negociado sale del ServerHello; un HelloRetryRequest no cuenta como respuesta final. En TLS 1.2 la curva está en ServerKeyExchange.
4. **SSH**: KEXINIT de ambos lados. Se negocia el primer algoritmo del cliente que el servidor también tenga; ignora los marcadores `ext-info-*` y `kex-strict-*`.
5. **QUIC**: descifrar los paquetes Initial (sus claves son públicas, RFC 9001) con la biblioteca `cryptography`. Es la última rebanada; sin ella, el tráfico QUIC se cuenta y se marca `unknown`.
6. **Resultado por conexión**: cliente, servidor, puerto, nombre (SNI), protocolo, versión, grupo, estado y motivo.

| Estado | Motivo | Significa |
|---|---|---|
| `pq` | `ok` | el servidor eligió un grupo postcuántico |
| `classical` | `server` | el cliente lo ofreció y el servidor no lo quiso |
| `classical` | `client` | el cliente ni lo ofreció |
| `classical` | `old_protocol` | TLS 1.2 o anterior |
| `unknown` | `no_answer`, `resumed`, `unsupported` | no se ha visto lo suficiente |

7. **Orden** `twinlock scan ARCHIVO [--json]`. Tabla legible en 80 columnas con un resumen en una frase; el JSON tiene esquema con versión.

Códigos de grupo de partida, que hay que contrastar con el registro "TLS Supported Groups" de IANA: X25519MLKEM768 = 0x11EC, SecP256r1MLKEM768 = 0x11EB, SecP384r1MLKEM1024 = 0x11ED, MLKEM512/768/1024 = 0x0200/0x0201/0x0202. Los borradores de Kyber (0x6399, 0x639A) cuentan como `pq` con una marca `draft`. En SSH: `mlkem768x25519-sha256`, `sntrup761x25519-sha512` y variantes.

## Banco de pruebas

Un generador en `tools/fixtures` crea conexiones reales con otra pila TLS (la de Go sirve desde la 1.24) y las guarda en capturas sintéticas, junto a un JSON con el resultado esperado **según cómo se configuró cada conexión**. Las capturas se guardan en el repo; Go solo hace falta para rehacerlas. Usa sockets TCP locales: las tuberías en memoria se bloquean con facilidad.

Casos mínimos: híbrido aceptado; servidor que lo rechaza; cliente que no lo ofrece; HelloRetryRequest; TLS 1.2 con ECDHE y con RSA; sesión reanudada; sin respuesta del servidor; desordenado; duplicado; vuelta a cero del contador; captura cortada; IPv6; VLAN; SSH postcuántico y clásico; QUIC postcuántico y clásico.

## Criterios de aceptación

- [ ] `uv run pytest -q tests/scenarios tests/unit` pasa con todos los casos anteriores.
- [ ] **Nunca miente a favor:** quitando las respuestas del servidor de cualquier captura, ninguna conexión sale `pq` ni `classical`.
- [ ] Con 500 capturas dañadas al azar (Hypothesis) no se cae ni se cuelga.
- [ ] En CI, `tshark` da el mismo grupo que Twinlock en todas las capturas TLS de prueba.
- [ ] Una captura sintética de 100 MB se lee en menos de 60 s y con menos de 300 MB de memoria.
- [ ] `make demo` muestra la tabla de ejemplo.
- [ ] Un nombre de servidor con códigos de control de terminal sale escapado en la tabla.

## Prueba de Roberto

Instalar Wireshark, capturar dos minutos de su propio tráfico mientras navega, guardar y ejecutar `uv run twinlock scan ~/Desktop/mi-red.pcapng`. La captura no se sube a ningún sitio.

## Cuidado con

- Con ECH, el nombre visible es una tapadera: márcalo.
- Las tarjetas de red modernas agrupan paquetes: la longitud IP puede venir a 0.

## Fuera de esta fase

Captura en vivo, certificados e interfaz.
