# Fase 3. Inventario

**Objetivo:** convertir lo observado en el inventario criptográfico que piden las guías, añadiendo lo que mirando no se ve: certificados y firmas.
**Roberto verá:** un informe en español, listo para enseñar a una empresa, generado con una orden.

## Qué construir

1. **Sondas con permiso**: `twinlock probe --targets objetivos.toml`. Solo pregunta a lo que está en la lista. Para cada objetivo: versiones de TLS, si acepta intercambio postcuántico, y la cadena de certificados (algoritmo, tamaño de clave, caducidad).
   - Truco para no implementar criptografía: un ClientHello que anuncia grupos postcuánticos sin enviar clave provoca un HelloRetryRequest, y ahí el servidor revela cuál prefiere.
   - La cadena se lee con las bibliotecas estándar. Si no entienden un algoritmo nuevo, `unknown`.
2. **Frenos de seguridad**: sin lista no arranca; rechaza rangos mayores que /24; una conexión por segundo y objetivo como máximo; `--dry-run` enseña qué haría.
3. **Inventario estándar (CBOM)**: exportar a CycloneDX 1.6 o superior con `cyclonedx-python-lib`. El formato no sabe expresar qué se negoció entre dos máquinas; eso va en `properties` con prefijo `twinlock:`.
4. **Informe en español**: `twinlock report --lang es`, en HTML autónomo y Markdown. Campos de la hoja de ruta del CCN: tipo de activo, localización, valor de los datos, clasificación, algoritmos y fortaleza, versiones de protocolo y mapa de dependencias. Lo que Twinlock no puede saber queda como "por completar", sin inventar.
   - Primera página para un directivo: cuántas conexiones, cuántas por cambiar y las cinco más urgentes.
5. **Importar varias fuentes** y unirlas sin duplicar: capturas y sondas.

Antes de escribir el informe, consulta la versión vigente de la "Hoja de ruta de la transición a criptografía postcuántica en España" y de la guía CCN-TEC 009 en ccn.cni.es.

## Criterios de aceptación

- [ ] Contra servidores de prueba locales con configuración conocida, la sonda acierta en todos los casos, incluido uno que cuelga la conexión y otro con certificado caducado.
- [ ] Sin lista, con un /16 o con un dominio fuera de la lista, se niega y explica por qué.
- [ ] El CBOM valida contra el esquema oficial en las pruebas.
- [ ] El informe de ejemplo se genera en menos de 5 s, se lee bien impreso y en el móvil, y dice claramente que no certifica nada.
- [ ] Ningún archivo generado contiene valores de claves ni contenido: prueba que los busca.

## Cuidado con

- Un sitio detrás de un balanceador puede contestar distinto cada vez: repite y guarda todas las respuestas.
- Un certificado clásico con intercambio postcuántico es lo normal hoy: son dos ejes distintos y se muestran por separado.

## Fuera de esta fase

Escanear redes para descubrir equipos.
