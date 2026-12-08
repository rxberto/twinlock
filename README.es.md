<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/assets/banner-dark.svg">
    <img src="docs/assets/banner-light.svg" alt="Twinlock: prueba el cambio en una copia de tu red" width="100%">
  </picture>
</p>

<p align="center">
  <a href="https://github.com/rxberto/twinlock/actions/workflows/ci.yml"><img alt="CI" src="https://github.com/rxberto/twinlock/actions/workflows/ci.yml/badge.svg?branch=main"></a>
  <a href="https://scorecard.dev/viewer/?uri=github.com/rxberto/twinlock"><img alt="OpenSSF Scorecard" src="https://api.scorecard.dev/projects/github.com/rxberto/twinlock/badge"></a>
  <a href="LICENSE"><img alt="Licencia: Apache 2.0" src="https://img.shields.io/badge/licencia-Apache%202.0-blue"></a>
  <img alt="Python 3.12+" src="https://img.shields.io/badge/python-3.12%2B-blue">
  <img alt="Versión 0.2" src="https://img.shields.io/badge/versi%C3%B3n-0.2-orange">
</p>

<p align="center"><a href="README.md">English</a> · <b>Español</b></p>

**Twinlock hace una copia digital de tu red y te dice qué conexiones se romperán al pasar a criptografía postcuántica, antes de hacer el cambio.**

> [!NOTE]
> Versión 0.2: Twinlock lee una captura de red y te dice, conexión a conexión, si el intercambio de claves ya es postcuántico y quién lo está frenando. El gemelo y el simulador vienen después: mira la [tabla de estado](#estado).

## Pruébalo

```bash
make demo        # o: uv run twinlock scan examples/office.pcapng
```

<p align="center"><img src="docs/assets/scan-demo.svg" alt="twinlock scan sobre la captura de ejemplo: 2 conexiones postcuánticas, 4 clásicas y 2 desconocidas, una de ellas un saludo fallido y otra una oferta descartada por demasiado grande" width="700"></p>

El ejemplo es una oficina pequeña inventada. La intranet ya usa candados postcuánticos; el correo, las nóminas y la impresora no, cada uno por un motivo distinto; el servidor de copias nunca contestó a una oferta que ocupaba dos paquetes; y el servidor de un socio rechazó a un cliente que solo habla postcuántico. Para mirar tu propio tráfico, captura unos minutos con Wireshark o `tcpdump` y analiza el archivo. Nunca sale de tu máquina.

```bash
sudo tcpdump -i en0 -w ~/Desktop/mi-red.pcap 'tcp port 443 or tcp port 22 or udp port 443'
uv run twinlock scan ~/Desktop/mi-red.pcap               # añade --json para programas
```

## Instalación

Necesitas `git`, `make` y `curl` en macOS o Linux. Si no tienes [uv](https://docs.astral.sh/uv/), `make setup` lo instala en `~/.local/bin` (su instalador puede añadir esa carpeta al perfil de tu terminal; abre después una terminal nueva). uv trae el Python adecuado (3.12 o posterior) y deja las dependencias en la carpeta `.venv` del proyecto.

```bash
git clone https://github.com/rxberto/twinlock.git
cd twinlock
make setup
make demo
```

Aún no hay paquete en PyPI.

## Explicado fácil

Todo lo que haces en internet va protegido por candados hechos de matemáticas. Los ordenadores cuánticos del futuro podrán abrir casi todos los candados de hoy, así que todas las empresas tienen que cambiarlos por otros nuevos y más fuertes. Hay dos problemas:

- **Nadie sabe dónde están todos los candados.** Una red grande tiene miles de conexiones, y cada una elige su candado al empezar.
- **Los candados nuevos son mucho más grandes.** En una fibra rápida no se nota. En un enlace por satélite o en un cajero antiguo, el candado grande puede no caber, y la conexión no llega a empezar.

Twinlock escucha cómo empiezan tus conexiones (hoy), hace una copia de tu red en tu propio ordenador, prueba los candados nuevos en la copia y te dice qué se rompería y qué cambiar primero (lo siguiente). La red de verdad no se toca nunca.

## Explicado en detalle

```mermaid
flowchart LR
  A["Observar<br/>qué negocia de verdad<br/>cada conexión"] --> B["Copiar<br/>la red en un<br/>gemelo digital"]
  B --> C["Cambiar<br/>la criptografía<br/>en la copia"]
  C --> D["Planear<br/>qué cambiar primero<br/>y qué se rompería"]
```

**Observar (0.2, disponible).** Un lector escrito para Twinlock, sin bibliotecas de paquetes debajo, abre archivos `pcap`/`pcapng` (Ethernet, VLAN, bucle local, Linux "cooked", IPv4, IPv6), recompone los flujos TCP y lee los saludos que viajan sin cifrar: ClientHello/ServerHello de TLS (con HelloRetryRequest y el ServerKeyExchange de TLS 1.2), KEXINIT de SSH y los paquetes Initial de QUIC, que descifra con las claves públicas del RFC 9001. Cada conexión recibe un veredicto:

| Estado | Motivo | Significa |
|---|---|---|
| `pq` | `ok` | el servidor eligió un grupo postcuántico, como `X25519MLKEM768` o `mlkem768x25519-sha256` |
| `classical` | `server` | el cliente lo ofreció y el servidor no lo quiso |
| `classical` | `client` | el cliente ni lo ofreció (o, en SSH, puso antes un método clásico) |
| `classical` | `old_protocol` | TLS 1.2 o anterior, que no tiene intercambio postcuántico |
| `classical` | `partial` | no se capturó el principio de la conexión, así que no se sabe quién lo frenó |
| `unknown` | `failed` | el servidor contestó con una alerta (`handshake_failure`, `protocol_version`…): la conexión no llegó a empezar |
| `unknown` | `no_answer`, `partial`, `resumed`, `unsupported`, `invalid` | no se ha visto lo suficiente para decirlo, o la respuesta no tiene sentido |

Cuando la causa es probable, Twinlock añade una pista: `pq_only` (el cliente solo ofreció postcuántico, así que un servidor sin él tiene que rechazarlo) o `large_hello` (nadie confirmó un ClientHello que necesitó más de un paquete y el cliente se rindió: algunos equipos antiguos descartan lo que no cabe en uno). Las pistas dicen "probable", nunca "seguro".

Una conexión solo es `pq` o `classical` cuando se ha visto la respuesta del servidor: las pruebas quitan de todas las capturas cada paquete que envió el servidor (y después también el SYN) y comprueban que no se juzga nada. Cada situación es un [escenario](tests/scenarios/data): una captura hecha por pilas reales (`crypto/tls` de Go, `x/crypto/ssh`, `quic-go`) con la respuesta esperada al lado, contrastada con `tshark` de Wireshark. Una captura de 100 MB con saludos completos se lee en menos de dos segundos con unos 30 MB de memoria; la prueba admite hasta 60 s y 300 MB (`make test-all`). Cómo está organizado el código: [arquitectura](docs/architecture/README.md); qué puede salir mal y qué lo impide: [modelo de amenazas](docs/security/threat-model.md); de dónde sale cada número y código: [fuentes](docs/research/sources.md) (en inglés).

**Lo siguiente.** Inventario con sondas opcionales a los equipos que pongas en una lista y exportación CBOM (0.3); el gemelo en un archivo SQLite con historial (0.4); un mapa en el navegador (0.5); un simulador de saludos postcuánticos por fibra, 4G y satélite (0.6–0.7); un plan de migración explicado (0.8).

Por qué importa el tamaño: una firma ML-DSA-65 ocupa 3.309 bytes ([FIPS 204](https://doi.org/10.6028/NIST.FIPS.204), tabla 2) y una clave pública ML-KEM-768, 1.184 bytes ([FIPS 203](https://doi.org/10.6028/NIST.FIPS.203), tabla 3). La firma ECDSA P-256 y la clave pública X25519 a las que sustituyen ocupan unos 72 y 32 bytes.

## Límites

- Lee capturas; todavía no captura tráfico en vivo.
- En TLS 1.3 el certificado va cifrado, así que no se ven las firmas; para eso están las sondas de la versión 0.3.
- Con Encrypted Client Hello el nombre visible es una tapadera; Twinlock lo marca con `(ECH)`.
- Un saludo QUIC que falla sale como "sin respuesta" (su alerta viaja en una trama que Twinlock aún no lee), y la pista del tamaño de paquete solo cubre TLS sobre TCP.
- No rompe cifrados ni lee lo que llevan las conexiones, no envía datos a ningún sitio, no cambia tu red y no certifica el cumplimiento de ninguna norma.

Úsalo solo en redes tuyas o con permiso por escrito para analizarlas.

## Estado

<!-- status:start -->
**0 de 9 fases hechas.**

| Versión | Fase | Estado |
|---|---|---|
| 0.1.0 | Cimientos | **En revisión** |
| 0.2.0 | Sensor | **En revisión** |
| 0.3.0 | Inventario | Pendiente |
| 0.4.0 | Gemelo | Pendiente |
| 0.5.0 | Interfaz | Pendiente |
| 0.6.0 | Simulador | Pendiente |
| 0.7.0 | Satélites y cuántica | Pendiente |
| 0.8.0 | Aprendizaje y agente | Pendiente |
| 1.0.0 | Lanzamiento | Pendiente |
<!-- status:end -->

## Colaborar

Ideas, preguntas y errores son bienvenidos en [Issues](https://github.com/rxberto/twinlock/issues) y [Discussions](https://github.com/rxberto/twinlock/discussions), en inglés o en español. [CONTRIBUTING.md](CONTRIBUTING.md) explica en una página cómo montarlo, probarlo y proponer un cambio. Los problemas de seguridad van por [SECURITY.md](SECURITY.md), no por incidencias públicas. El plan detallado está en [docs/plan](docs/plan/PLAN.md).

Casi todo el código lo escribe [Claude Code](https://claude.com/claude-code). Antes de llegar a `main` tiene que pasar el CI en Ubuntu y macOS, CodeQL y una revisión independiente contra los criterios de aceptación de la fase; el responsable del proyecto marca el rumbo y revisa el resultado. Las instrucciones que sigue están en [CLAUDE.md](CLAUDE.md).

## Licencia

[Apache 2.0](LICENSE). Si usas Twinlock en investigación, [CITATION.cff](CITATION.cff) explica cómo citarlo.
