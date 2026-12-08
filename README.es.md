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
  <a href="https://pypi.org/project/twinlock/"><img alt="Versión 1.0" src="https://img.shields.io/badge/versi%C3%B3n-1.0-orange"></a>
</p>

<p align="center"><a href="README.md">English</a> · <b>Español</b></p>

**Twinlock hace una copia digital de tu red y te dice qué conexiones se romperán al pasar a criptografía postcuántica, antes de hacer el cambio.**

<p align="center"><a href="docs/assets/twinlock-explained-es.mp4"><img src="docs/assets/video-poster-es.jpg" alt="Vídeo de un minuto: qué es Twinlock y para qué sirve, sin tecnicismos" width="640"></a><br><sub>Qué hace, en un minuto y sin tecnicismos (vídeo, 9 MB). Todas las pantallas son de la demo y todas las cifras, del banco de ejemplo.</sub></p>

## Pruébalo en un minuto

```bash
uvx twinlock demo
```

Abre en tu navegador un banco inventado de 201 máquinas, desde tu propio ordenador: sin configurar nada, sin enviar nada a ningún sitio y sin guardar nada cuando lo paras. Necesita [uv](https://docs.astral.sh/uv/getting-started/installation/); con Docker o `pip`, mira [Instalación](#instalación). O mira la [demo en la web](https://rxberto.github.io/twinlock/) sin instalar nada.

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/assets/ui-map-dark.jpg">
    <img src="docs/assets/ui-map-light.jpg" alt="El mapa del banco de ejemplo: el titular dice que de 505 conexiones, 202 necesitan candado nuevo; a la izquierda, grupos de equipos y cajeros por tipo de enlace; a la derecha, cada servicio con un candado abierto, cerrado o con interrogación, unidos por bandas tan anchas como sus conexiones" width="800">
  </picture>
</p>

## Tu propia red en cinco minutos

```bash
pip install twinlock          # necesita Python 3.12+; o: uv tool install twinlock (trae el suyo)
sudo tcpdump -i en0 -w mi-red.pcap 'tcp port 443 or tcp port 22 or udp port 443'   # unos minutos, y Ctrl-C
twinlock scan mi-red.pcap                              # qué conexiones son postcuánticas, y quién frena las demás
twinlock report mi-red.pcap -o informe.html            # un informe para enseñar
twinlock twin import mi-red.pcap && twinlock ui        # recordarla, y verla en un mapa
```

La captura nunca sale de tu ordenador. Paso a paso, con qué mirar en cada uno: [los primeros cinco minutos](docs/guide/first-5-minutes.es.md).

<p align="center"><img src="docs/assets/scan-demo.svg" alt="twinlock scan sobre la captura de ejemplo: 2 conexiones postcuánticas, 4 clásicas y 2 desconocidas, una de ellas un saludo fallido y otra una oferta descartada por demasiado grande" width="700"></p>

## Qué hace

- **Mirar:** lee los saludos de TLS, SSH y QUIC de una captura y da a cada conexión un veredicto: postcuántica, clásica (y quién la frena) o no se sabe.
- **Preguntar a tus servidores:** `twinlock probe` pregunta solo a los servidores de tu lista qué intercambio de claves y qué certificados aceptan.
- **Inventario:** un informe para quien decide y un CBOM estándar de CycloneDX.
- **Recordar:** un gemelo de tu red en tu ordenador que sabe qué cambió, qué depende de qué y qué cambiar primero.
- **¿Y si...?:** predice, enlace a enlace, si un cambio sigue funcionando, va más lento o se rompe, incluso hora a hora en un enlace por satélite.
- **Plan:** la migración por oleadas, primero los servidores, sin IA.
- **Preguntar:** tus preguntas con tus palabras, desde cualquier asistente de IA o con Claude, con todos los nombres cambiados por seudónimos, solo si lo enciendes.

Cada orden, con imágenes: [orden a orden](docs/guide/commands.es.md). Cómo funciona cada parte y cómo se prueba: [cómo funciona](docs/guide/how-it-works.es.md). Junto a Zeek y tshark con las mismas capturas: [la comparación](docs/comparison/README.es.md). Para organizaciones, con un caso de ejemplo y una primera semana: [Twinlock para organizaciones](docs/enterprise.es.md).

## Explicado fácil

Todo lo que haces en internet va protegido por candados hechos de matemáticas. Los ordenadores cuánticos del futuro podrán abrir casi todos los candados de hoy, así que todas las empresas tienen que cambiarlos por otros nuevos y más fuertes. Hay dos problemas:

- **Nadie sabe dónde están todos los candados.** Una red grande tiene miles de conexiones, y cada una elige su candado al empezar.
- **Los candados nuevos son mucho más grandes.** En una fibra rápida no se nota. En un enlace por satélite o en un cajero antiguo, el candado grande puede no caber, y la conexión no llega a empezar.

Twinlock escucha cómo empiezan tus conexiones, pregunta a los servidores que le digas cómo son sus candados y guarda una copia de tu red en tu propio ordenador que recuerda qué cambió, te dice qué cambiar primero y te lo dibuja como un mapa. También prueba los candados nuevos en la copia y te dice qué conexiones irían más lentas o se romperían, antes de tocar nada, y en qué orden cambiarlos. Si quieres, puedes preguntarle con tus palabras. La copia nunca toca la red de verdad; lo único que la toca es la sonda opcional, y solo en los servidores de tu lista.

## ¿Qué sale de mi red?

Nada, salvo que lo pidas. Twinlock lee los archivos que le das y guarda su gemelo en un único archivo de tu ordenador; la interfaz solo escucha en 127.0.0.1 y no carga nada de internet; no hay telemetría. Solo dos cosas llegan fuera, y las dos están apagadas hasta que las usas: `twinlock probe`, solo a los servidores de tu lista, y el chat, que manda a Anthropic preguntas con seudónimos y con tu propia cuenta. Nunca descifra lo que llevan las conexiones ni guarda valores de claves. Las preguntas de un responsable de seguridad, respondidas: [seguridad y privacidad](docs/security/faq.es.md).

## Instalación

| Cómo | Orden | Después |
|---|---|---|
| [uv](https://docs.astral.sh/uv/) | `uv tool install twinlock` | `twinlock --help` |
| pip (Python 3.12+) | `pip install twinlock` | `twinlock --help` |
| Docker (solo línea de órdenes) | `docker run --rm -v "$PWD:/data" ghcr.io/rxberto/twinlock scan mi-red.pcap` | |
| Desde el código | `git clone https://github.com/rxberto/twinlock.git && cd twinlock && make setup && make demo` | [CONTRIBUTING.md](CONTRIBUTING.md) |

macOS y Linux. El chat con IA y el servidor MCP necesitan `pip install 'twinlock[agent]'`. Cada versión va firmada, con su procedencia, el SBOM de lo que usa y el CBOM de la criptografía que emplea: [comprobar una versión](docs/deploy.md#checking-a-release) (en inglés).

## Límites

- Lee capturas; todavía no captura tráfico en vivo.
- La interfaz está en español e inglés; el informe que enseña, en español. La demo pública no lee capturas (para eso, `twinlock ui` en tu ordenador).
- En TLS 1.3 el certificado va cifrado en la captura; las firmas se ven con `twinlock probe`, solo en los servidores de tu lista.
- Las sondas hablan TLS sobre TCP; SSH y QUIC solo se ven en capturas. Si un servidor solo acepta un grupo postcuántico que el `ssl` de Python no ofrece, la sonda no puede leer su cadena de certificados. Con Python 3.12 solo se lee el certificado final (el informe lo dice). Si un nombre tiene varias direcciones, solo se sondea la primera.
- El informe sigue los campos de la hoja de ruta del CCN, pero no se ha podido contrastar con la versión vigente del documento.
- Con Encrypted Client Hello el nombre visible es una tapadera; Twinlock lo marca con `(ECH)`.
- Un saludo QUIC que falla sale como "sin respuesta" (su alerta viaja en una trama que Twinlock aún no lee), y la pista del tamaño de paquete solo cubre TLS sobre TCP.
- Los pesos del gemelo son supuestos, no medidas; cámbialos para que encajen con tu organización. Los perfiles de enlace (fibra, 4G, satélite) salen de las redes que declares, no del tráfico.
- Los tiempos del simulador son calculados, y suelen quedarse un 10-14 % por debajo de los del laboratorio en enlaces de menos de 50 ms. No cuenta el tiempo de CPU de ML-DSA ni ML-KEM, y aún no modela SSH (dice "no se sabe").
- Las horas de los satélites no tienen en cuenta el tiempo, el desvanecimiento de la señal cerca del horizonte, el cambio de un satélite a otro ni la mensajería de "guardar y reenviar" que suelen usar las constelaciones de banda estrecha. Las órbitas guardadas caducan en días: trae las tuyas con `--elements`.
- El modelo de claves cuánticas y el servidor de claves sirven para planificar y probar; ninguno es un aparato cuántico ni un almacén de claves seguro.
- Las respuestas del chat las escribe un modelo de lenguaje: pueden equivocarse aunque todas las cifras estén bien. Sus evaluaciones cuestan dinero, así que no se pasan en cada cambio.
- No rompe cifrados ni lee lo que llevan las conexiones, no envía datos a ningún sitio (salvo que enciendas el chat, y entonces solo con seudónimos), no cambia tu red y no certifica el cumplimiento de ninguna norma.

Úsalo solo en redes tuyas o con permiso por escrito para analizarlas.

## Estado

<!-- status:start -->
**5 de 9 fases hechas.**

| Versión | Fase | Estado |
|---|---|---|
| 0.1.0 | Cimientos | **Hecha** |
| 0.2.0 | Sensor | **Hecha** |
| 0.3.0 | Inventario | **Hecha** |
| 0.4.0 | Gemelo | **Hecha** |
| 0.5.0 | Interfaz | **Hecha** |
| 0.6.0 | Simulador | **En revisión** |
| 0.7.0 | Satélites y cuántica | **En revisión** |
| 0.8.0 | Aprendizaje y agente | **En revisión** |
| 1.0.0 | Lanzamiento | **En revisión** |
<!-- status:end -->

## Colaborar

Ideas, preguntas y errores son bienvenidos en [Issues](https://github.com/rxberto/twinlock/issues) y [Discussions](https://github.com/rxberto/twinlock/discussions), en inglés o en español. [CONTRIBUTING.md](CONTRIBUTING.md) explica en una página cómo montarlo, probarlo y proponer un cambio. Los problemas de seguridad van por [SECURITY.md](SECURITY.md), no por incidencias públicas. El plan detallado está en [docs/plan](docs/plan/PLAN.md).

Casi todo el código lo escribe [Claude Code](https://claude.com/claude-code). Antes de llegar a `main` tiene que pasar el CI en Ubuntu y macOS, CodeQL y una revisión independiente contra los criterios de aceptación de la fase; el responsable del proyecto marca el rumbo y revisa el resultado. Las instrucciones que sigue están en [CLAUDE.md](CLAUDE.md).

## Licencia

[Apache 2.0](LICENSE). Si usas Twinlock en investigación, [CITATION.cff](CITATION.cff) explica cómo citarlo.
