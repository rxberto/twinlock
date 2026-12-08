# Twinlock, orden a orden

Cada orden, con lo que enseña. Las órdenes suponen Twinlock instalado (`pip install twinlock`); desde una copia del repositorio, pon `uv run` delante. Los archivos de ejemplo están en [`examples/`](../../examples). [English](commands.md).

## Un informe para enseñar

```bash
twinlock report examples/office.pcapng examples/probe.json -o informe.html
```

<p align="center"><img src="../assets/report-es.png" alt="Primera página del informe de ejemplo: 8 servicios, 5 por cambiar, 2 ya postcuánticos, y las cinco conexiones más urgentes con qué hacer en cada una" width="700"></p>

Un solo archivo HTML (o Markdown con `-o informe.md`) que se abre en cualquier navegador, se lee bien en el móvil y se imprime limpio. La primera página es para quien decide; después va una ficha por servicio con los campos de la hoja de ruta del CCN. Lo que Twinlock no puede saber, como el valor de los datos, queda «por completar». No certifica nada, y lo dice. Para el inventario en formato estándar: `twinlock cbom ... -o cbom.json`.

## Preguntar a tus servidores

Lo que no se ve en una captura (los certificados de TLS 1.3 van cifrados) se puede preguntar. Escribe en un archivo los servidores que son tuyos, como en [`examples/targets.toml`](../../examples/targets.toml), y mira primero qué haría:

```bash
twinlock probe --targets mis-servidores.toml --dry-run
twinlock probe --targets mis-servidores.toml --json > sondas.json
```

<p align="center"><img src="../assets/probe-dry-run.svg" alt="twinlock probe --dry-run: la lista de equipos que contactaría y los cinco pasos con cada uno, sin enviar nada" width="700"></p>

Sin lista no pregunta a nadie, rechaza redes mayores que /24 y va despacio: como mucho una conexión por segundo a cada servidor.

## Recordar la red

```bash
twinlock twin bench --db bank.db       # the example bank: 201 machines, two months
twinlock twin changes --db bank.db --from 2026-10-31 --to 2026-11-30
```

<p align="center"><img src="../assets/twin-changes.svg" alt="twinlock twin changes en el banco de ejemplo entre octubre y noviembre de 2026: 11 cambios, entre ellos una sucursal nueva, tres cajeros que dejan de verse, el correo que pasa a postcuántico y las nóminas que pasan a TLS 1.3" width="624"></p>

Importa tus capturas y archivos de sonda cada semana o cada mes a un único archivo en tu ordenador, y hazle preguntas:

```bash
twinlock twin import mi-red.pcap sondas.json             # repetirlo no hace daño
twinlock twin changes --from 2026-10-31 --to 2026-11-30  # qué cambió
twinlock twin depends payroll.example                    # a quién afectaría
twinlock twin priorities                                 # qué cambiar primero, y por qué
```

Cada prioridad enseña su cuenta, y cada número de esa cuenta es un peso que puedes cambiar en un archivo. Lo que no se ve en 30 días deja de contar, y vuelve con su historia si reaparece. Por ahora los mensajes de `twinlock twin` están en inglés.

## Verlo en un mapa

**[Abre la demo](https://rxberto.github.io/twinlock/)**: un banco de ejemplo de 201 máquinas, en tu navegador, sin instalar nada. O en tu ordenador:

```bash
twinlock demo                     # the example bank in your browser
twinlock ui --db twin.db      # tu propio gemelo
```

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="../assets/ui-map-dark.jpg">
    <img src="../assets/ui-map-light.jpg" alt="El mapa del banco de ejemplo: el titular dice que de 505 conexiones, 202 necesitan candado nuevo; a la izquierda, grupos de equipos y cajeros por tipo de enlace; a la derecha, cada servicio con un candado abierto, cerrado o con interrogación, unidos por bandas tan anchas como sus conexiones" width="800">
  </picture>
</p>

El titular da la respuesta primero. A la izquierda, quién se conecta, agrupado por tipo de enlace; a la derecha, cada servicio con su candado: cerrado (postcuántico), abierto (clásico) o con interrogación (no se sabe), del más urgente al que ya está bien. Pulsa un servicio y lees, en lenguaje llano, qué pasa, quién lo frena y qué hacer; el detalle técnico está a un clic. También puedes soltar una captura en la página para mirarla, y ver o descargar el informe. Habla español o inglés, según tu navegador, y se puede usar solo con el teclado y en el móvil, donde la lista va antes que el mapa.

<p align="center">
  <img src="../assets/ui-sheet.jpg" alt="La ficha de atm-switch.example: candado antiguo; el servidor no acepta el nuevo; lo usan 40 cajeros por 4G y 17 por satélite; prioridad 12,5" width="520">
  <img src="../assets/ui-phone.jpg" alt="El mismo mapa en un móvil: el titular, los filtros y la lista de servicios con sus candados" width="200">
</p>

Nada sale de tu ordenador: la interfaz se sirve desde 127.0.0.1, no carga nada de internet y una captura que sueltes se lee y se olvida.

## ¿Y si lo cambio?

```bash
twinlock simulate --db twin.db --change hybrid-mldsa87-full --client-cert
twinlock simulate --profile geo --change hybrid-mldsa65   # un tipo de enlace, con cada dato
```

<p align="center"><img src="../assets/simulate-demo.svg" alt="twinlock simulate sobre el banco de ejemplo con certificados ML-DSA-87, cadena larga y certificados de cliente: de 504 enlaces, 458 funcionan, 7 se rompen y 39 no se sabe; los 7 que se rompen son cajeros por satélite de banda estrecha, cuya conexión tardaría 10,95 s cuando esperan 10" width="760"></p>

Elige un cambio (el intercambio de claves híbrido, certificados ML-DSA, una cadena larga, certificados de cliente) y Twinlock te dice, para cada enlace de tu red, cuánto tarda hoy una conexión y cuánto tardará después, y si sigue bien, va más lenta o se rompe, y por qué. En el banco de ejemplo se rompen los cajeros conectados por satélite de banda estrecha: con los certificados más grandes, su conexión tardaría 11 segundos y ellos se rinden a los 10. Cada cifra está calculada con un modelo, y cada dato de entrada dice si es medido (con su fuente), calculado o supuesto. Ante la duda dice "no se sabe": un protocolo que aún no sabe calcular (SSH) o un enlace por satélite del que el archivo de alias no dice el tipo, si la respuesta depende de ello. La misma respuesta está en la página "¿Y si lo cambio?" de la interfaz, que marca cada grupo en el mapa.

<p align="center"><img src="../assets/ui-whatif.jpg" alt="La página ¿Y si lo cambio?, en inglés: de 504 conexiones, 458 siguen bien, 0 van más lentas, 7 se rompen y 39 no se sabe; una tabla con los cajeros por satélite de banda estrecha rompiéndose (3,33 s hoy, 10,95 s después, más de lo que espera el equipo), SSH aún sin modelar, cajeros por un satélite de tipo sin decir como no se sabe, y el resto de enlaces bien" width="760"></p>

El modelo se comprobó contra un laboratorio de conexiones TLS reales (Go, X25519MLKEM768) por enlaces emulados: en 8 tipos de enlace y 4 cambios, sus tiempos medianos quedan a menos del 15 % de los del laboratorio ([la tabla](../simulator/calibration.md), en inglés).

## Satélites, hora a hora

```bash
twinlock satellite --aliases examples/aliases.toml --change hybrid-mldsa65   # o hybrid, hybrid-mldsa87-full
```

Un satélite de órbita baja solo pasa por encima unos minutos cada vez, así que una conexión solo puede empezar mientras hay uno a la vista y tiene que acabar antes de que se esconda. Dile al archivo de alias dónde está una red y qué satélites usa, y Twinlock calcula, hora a hora, si sus equipos siguen conectando después del cambio, por qué, y el arreglo más barato (cadena más corta, reanudar sesiones, comprimir certificados, dejar la conexión abierta). Usa datos de órbita guardados con Twinlock, así que funciona sin conexión, y cuando esos datos son demasiado viejos para fiarse dice "no se sabe" en vez de adivinar. Para un satélite geoestacionario da la distancia y la ida y vuelta que impone solo esa distancia.

<p align="center"><img src="../assets/ui-satellite.jpg" alt="La página Satélites: un satélite geoestacionario a 38.088,7 km con 508,2 ms de ida y vuelta solo por la distancia; los cajeros remotos por ORBCOMM, con órbitas de hace 1,3 días y 60 s de espera; 23 horas funcionan y 1 no; una tira de 24 horas y una tabla con, para cada hora, la parte de la hora en que una conexión nueva llega hoy y después, y por qué (un satélite se ve hasta 11 minutos y el saludo tarda unos 12 s; a la 01:00 no pasa ningún satélite)" width="760"></p>

## Riesgo cuántico y claves cuánticas

```bash
twinlock quantum risk      # qué datos seguirían siendo secretos cuando un ordenador cuántico pueda leerlos
twinlock quantum qkd       # cuánta clave da cada enlace de una red de claves cuánticas
```

La criptografía postcuántica y la distribución cuántica de claves son cosas distintas; [esta página](../quantum.md) (en inglés) explica las dos sin tecnicismos, y por qué las agencias de seguridad recomiendan la primera. `quantum risk` aplica la desigualdad de Mosca a los tipos de datos que pongas, frente a escenarios publicados con su fuente: Twinlock no adivina ninguna fecha. `quantum qkd` da cuánta clave hace cada enlace de una red metropolitana inventada, con un modelo que reproduce un resultado publicado (el mejor número de fotones y el límite de 142 km), y `quantum keyserver` arranca en tu equipo un servidor de claves simulado con la interfaz ETSI GS QKD 014, para probar aplicaciones.

## Qué cambiar primero

```bash
twinlock plan --db bank.db --budget 10      # tareas por oleada; --json para máquinas
```

<p align="center"><img src="../assets/plan-demo.svg" alt="twinlock plan sobre el banco de ejemplo: 45 tareas en 5 oleadas de 10 como mucho; la oleada 1 activa el intercambio de claves híbrido en los servidores que lo rechazan, de más a menos urgente (atm-switch.example, tax-office.example, insurer.example, payroll.example), cada uno con el motivo de ir primero" width="760"></p>

Twinlock reparte en oleadas el paso al intercambio de claves híbrido postcuántico, con reglas y sin IA: primero los servidores (un servidor que lo ofrece no rompe a nadie) y después los clientes que los usan; los enlaces que el simulador dice que se rompen se arreglan antes, y los que no sabe se revisan antes; lo más urgente, primero; y no más tareas por oleada de las que digas que tu equipo puede hacer. Cada tarea dice por qué está y a qué espera. El mismo gemelo da siempre el mismo plan.

## Preguntar con tus palabras

```bash
twinlock mcp --db bank.db                       # las herramientas de solo lectura del gemelo, para cualquier asistente de IA
twinlock ask "¿Qué cambio primero?" --db bank.db --preview   # ver lo que se enviaría
```

`twinlock mcp` deja que un asistente de IA de tu equipo (Claude Desktop, Claude Code y otros) pregunte al gemelo con seis herramientas que solo leen. `twinlock ask`, y la página "Preguntar" de la interfaz con `twinlock ui --chat`, mandan tu pregunta a Claude con tu propia cuenta de Anthropic. Los dos están apagados hasta que los usas. Antes de que salga nada, cada equipo, dirección y nombre se cambia por un seudónimo (`machine_3`, `address_5`), y puedes ver la pregunta tal como se enviará; cada conversación tiene un tope de gasto, cada respuesta dice lo que costó y se avisa de cualquier cifra que no salga de Twinlock. [Cómo funciona](../agent.md) (en inglés).
