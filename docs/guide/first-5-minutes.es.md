# Los primeros cinco minutos

De cero a tu propia red en un mapa. macOS o Linux, Python 3.12 o posterior. [English](first-5-minutes.md).

## 1. Instalar (un minuto)

```bash
pip install twinlock          # o, con uv: uv tool install twinlock
twinlock demo                 # opcional: el banco de ejemplo en tu navegador; Ctrl-C para parar
```

## 2. Capturar unos minutos de tráfico (dos minutos)

Solo en una red tuya o con permiso por escrito para analizarla. Twinlock lee archivos; la captura la hace `tcpdump` (viene con macOS y casi todos los Linux) o Wireshark. Solo importa el comienzo de cada conexión, así que el filtro se queda con los puertos donde ocurren los saludos postcuánticos:

```bash
sudo tcpdump -i en0 -w mi-red.pcap 'tcp port 443 or tcp port 22 or udp port 443'
```

`en0` suele ser el wifi o el cable en un Mac; en Linux suele ser `eth0` o `wlan0` (`tcpdump -D` los enumera). Déjalo mientras la gente trabaja y páralo con Ctrl-C. El archivo se queda en tu ordenador; Twinlock nunca lo envía a ningún sitio.

¿No tienes una captura? Usa la de ejemplo: `examples/office.pcapng` en el [repositorio](https://github.com/rxberto/twinlock/tree/main/examples).

## 3. Leerla (treinta segundos)

```bash
twinlock scan mi-red.pcap
```

Cada conexión tiene una línea y un motivo:

```text
STATE     SERVER                NAME                 KEY EXCHANGE
PQ        198.51.100.10:443     intranet.example     X25519MLKEM768
          TLS 1.3, server chose post-quantum
CLASSICAL 198.51.100.11:993     mail.example         x25519
          TLS 1.3, server refused post-quantum
CLASSICAL 198.51.100.12:443     payroll.example      x25519
          TLS 1.2, protocol too old for post-quantum
UNKNOWN   203.0.113.40:443      backup.example       -
          TLS, no server answer seen
```

- **PQ**: ya es postcuántica.
- **CLASSICAL**: todavía no, y por qué: el servidor lo rechazó, el cliente no lo pidió o el protocolo es demasiado antiguo. Eso te dice a quién llamar.
- **UNKNOWN**: no se vio lo bastante para decirlo. Twinlock nunca supone que algo es seguro.

Por ahora la salida de la terminal está en inglés.

## 4. Un informe para compartir (treinta segundos)

```bash
twinlock report mi-red.pcap -o informe.html
```

Un archivo HTML: la primera página para quien decide y después una ficha por servicio. Para un inventario estándar: `twinlock cbom mi-red.pcap -o cbom.json`.

## 5. Recordarla y verla (un minuto)

```bash
twinlock twin import mi-red.pcap
twinlock ui
```

El gemelo es un archivo, `twin.db`, en la carpeta en la que estás. `twinlock ui` abre el mapa en tu navegador, servido desde tu propio ordenador. Importa capturas nuevas cada semana o cada mes y el gemelo te dirá qué cambió.

## Después

- Qué se rompería con los certificados nuevos: `twinlock simulate --db twin.db --change hybrid-mldsa65`
- Qué cambiar primero: `twinlock plan --db twin.db`
- Los certificados que una captura no enseña: escribe la lista de tus servidores y ejecuta `twinlock probe --targets mis-servidores.toml --dry-run`

Todas las órdenes: [orden a orden](commands.es.md). Qué sale de tu ordenador y qué no: [seguridad y privacidad](../security/faq.es.md).
