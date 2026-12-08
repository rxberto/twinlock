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
  <img alt="Estado: primeras fases" src="https://img.shields.io/badge/estado-primeras%20fases-orange">
</p>

<p align="center"><a href="README.md">English</a> · <b>Español</b></p>

**Twinlock hace una copia digital de tu red y te dice qué conexiones se romperán al pasar a criptografía postcuántica, antes de hacer el cambio.**

> [!NOTE]
> Primeras fases. Hoy Twinlock se instala, arranca y se prueba solo con cada cambio, pero todavía no analiza redes. La [tabla de estado](#estado) dice qué viene después.

## Pruébalo

Después de `make setup` (mira [Instalación](#instalación)). Si uv no estaba instalado, abre antes una terminal nueva, o usa `make demo`.

```console
$ uv run twinlock --version
0.1.0
$ uv run twinlock --help
usage: twinlock [-h] [--version]

Twinlock builds a digital twin of your network and tells you which connections
will break when you switch to post-quantum cryptography.

options:
  -h, --help  show this help message and exit
  --version   show program's version number and exit

Early development: only --version and --help work for now.
```

## Instalación

Necesitas `git`, `make` y `curl` en macOS o Linux. Si no tienes [uv](https://docs.astral.sh/uv/), `make setup` lo instala en `~/.local/bin` (su instalador puede añadir esa carpeta al perfil de tu terminal). uv trae el Python adecuado (3.12 o posterior) y deja las dependencias en la carpeta `.venv` del proyecto.

```bash
git clone https://github.com/rxberto/twinlock.git
cd twinlock
make setup
make demo
```

`make demo` muestra la versión. Aún no hay paquete en PyPI.

## Explicado fácil

Todo lo que haces en internet va protegido por candados hechos de matemáticas. Los ordenadores cuánticos del futuro podrán abrir casi todos los candados de hoy, así que todas las empresas tienen que cambiarlos por otros nuevos y más fuertes. Hay dos problemas:

- **Nadie sabe dónde están todos los candados.** Una red grande tiene miles de conexiones, y cada una elige su candado al empezar.
- **Los candados nuevos son mucho más grandes.** En una fibra rápida no se nota. En un enlace por satélite o en un cajero antiguo, el candado grande puede no caber, y la conexión no llega a empezar.

Twinlock mira cómo empiezan tus conexiones, hace una copia de tu red en tu propio ordenador, prueba los candados nuevos en la copia y te dice qué se rompería y qué cambiar primero. La red de verdad no se toca nunca.

## Explicado en detalle

```mermaid
flowchart LR
  A["Observar<br/>qué negocia de verdad<br/>cada conexión"] --> B["Copiar<br/>la red en un<br/>gemelo digital"]
  B --> C["Cambiar<br/>la criptografía<br/>en la copia"]
  C --> D["Planear<br/>qué cambiar primero<br/>y qué se rompería"]
```

1. **Observar** (0.2). Un lector pasivo de capturas `pcap`/`pcapng` analiza los saludos TLS y apunta, por cada pareja de cliente y servidor, los grupos de intercambio de claves que ofrece el ClientHello y el que elige el ServerHello (por ejemplo, el híbrido `X25519MLKEM768` frente al clásico `x25519`). Cada conexión recibe una de tres etiquetas: `pq`, `classical` o `unknown`. Solo es `pq` si se ha visto la respuesta del servidor; ante la duda, `unknown`.
2. **Inventario** (0.3). Sondas activas opcionales, solo contra los equipos que tú pongas en una lista, consultan lo que la captura pasiva no ve en TLS 1.3, como los algoritmos de firma de los certificados, y exportan un inventario criptográfico estándar (CBOM).
3. **Copiar** (0.4). Equipos, enlaces y dependencias se guardan en un solo archivo SQLite, con historial, para ver qué cambió entre dos capturas.
4. **Cambiar** (0.6–0.7). Un simulador repite cada saludo con los tamaños postcuánticos sobre el enlace por el que va (fibra, 4G, satélite, distribución cuántica de claves) y avisa de fragmentación, tiempos de espera agotados y problemas de MTU.
5. **Planear** (0.8). Un orden de migración con el motivo de cada paso. Un asistente de IA opcional explica el plan; solo ve datos seudonimizados y nunca calcula los números.

Por qué importa el tamaño: una firma ML-DSA-65 ocupa 3.309 bytes ([FIPS 204](https://doi.org/10.6028/NIST.FIPS.204), tabla 2) y una clave pública ML-KEM-768, 1.184 bytes ([FIPS 203](https://doi.org/10.6028/NIST.FIPS.203), tabla 3). La firma ECDSA P-256 y la clave pública X25519 a las que sustituyen ocupan unos 72 y 32 bytes.

Reglas que sigue el código: cada número dice si es `measured` (medido), `modelled` (modelado) o `assumed` (supuesto); solo se guardan metadatos del saludo, nunca contenido ni valores de claves; nada sale de tu máquina y no hay telemetría. Los valores esperados de las pruebas vienen de otras pilas TLS (Go, OpenSSL) o de `tshark`, nunca de lo que dice el propio Twinlock.

## Qué no hace

- Romper cifrados ni leer lo que llevan tus conexiones. Solo mira el saludo inicial.
- Enviar tus datos a ningún sitio. Todo funciona en tu máquina.
- Cambiar tu red. Propone; tú decides.
- Certificar el cumplimiento de ninguna norma.

Úsalo solo en redes tuyas o con permiso por escrito para analizarlas.

## Estado

<!-- status:start -->
**0 de 9 fases hechas.**

| Versión | Fase | Estado |
|---|---|---|
| 0.1.0 | Cimientos | **En revisión** |
| 0.2.0 | Sensor | **En curso** |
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
