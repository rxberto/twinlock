# Twinlock para organizaciones

Qué da Twinlock a una organización que tiene que pasar a criptografía postcuántica, cómo es una primera semana y un ejemplo. [English](enterprise.md).

## El problema que resuelve

Las agencias de seguridad piden a las organizaciones pasar a criptografía postcuántica en los próximos años, empezando por un inventario. Dos cosas lo complican: nadie sabe dónde se decide la criptografía de cada conexión, y las claves y firmas nuevas son mucho más grandes, así que los enlaces lentos, con pérdidas o vigilados por equipos antiguos pueden dejar de funcionar. Descubrirlo en producción es una caída del servicio.

Twinlock responde con datos que no salen de tus máquinas:

| Pregunta | Respuesta | Quién la lee |
|---|---|---|
| ¿Dónde estamos? | Cada conexión: postcuántica, clásica (y quién la frena) o no se sabe | Equipo de seguridad |
| ¿Qué tenemos? | Un informe con los campos de la hoja de ruta postcuántica del CCN, y un CBOM de CycloneDX | Auditoría, dirección |
| ¿Qué se rompe si cambiamos? | Para cada enlace, el tiempo del saludo hoy y mañana, y si sigue funcionando, va más lento o se rompe | Redes y operaciones |
| ¿En qué orden? | Tareas por oleadas, primero los servidores, lo más urgente primero, dentro de lo que puede hacer tu equipo | Responsable del proyecto |
| ¿Qué cambió este mes? | La historia del gemelo | Todos |

## Un ejemplo: el banco inventado

La demo (`uvx twinlock demo`, o [en la web](https://rxberto.github.io/twinlock/)) es un banco con 201 máquinas, dos meses de capturas y sondas, oficinas, sucursales y cajeros por fibra, 4G y satélite. Todo es inventado; cada cifra de abajo es lo que Twinlock da para él, y puedes comprobarla.

- **Inventario.** De 505 conexiones, 202 necesitan candado nuevo. El correo pasó a postcuántico en noviembre; las nóminas pasaron a TLS 1.3 pero siguen siendo clásicas.
- **Qué cambiar primero.** El conmutador de los cajeros (`atm-switch.example`) va primero, con prioridad 12,5: clásico, lo usan cajeros por satélite, sus datos deben seguir secretos 10 años y su servidor rechaza el intercambio de claves híbrido. Se enseña la cuenta, y cada peso se puede cambiar.
- **Qué se rompe.** Con certificados ML-DSA-87, la cadena completa y certificados de cliente, 458 de 504 enlaces siguen funcionando, 7 se rompen y de 39 todavía no se puede saber. Los 7 son cajeros con un enlace por satélite de banda estrecha: su saludo pasa de 3,33 s a 10,95 s, y se rinden a los 10. `twinlock satellite` calcula después, hora a hora, cuándo pueden conectarse y prueba primero los arreglos más baratos: una cadena más corta, reanudar la sesión, comprimir el certificado.
- **Plan.** 45 tareas en 5 oleadas de 10 como mucho.

## Una primera semana

1. **Día 1. Instalar y mirar la demo.** `pip install twinlock`, en un portátil o un servidor vuestro. Sin cuenta, sin clave de licencia, sin conexiones hacia fuera.
2. **Días 1 y 2. Capturar.** De unos minutos a una hora de saludos en dos o tres puntos (la salida del centro de datos, una sucursal, la red de cajeros) con `tcpdump`. Solo se usan los metadatos del saludo.
3. **Día 3. Describir.** Un archivo de alias con los nombres de vuestras máquinas, redes y enlaces (fibra, 4G, satélite), y una lista de vuestros servidores para `twinlock probe`.
4. **Día 4. Leer.** El informe y el mapa, y después el simulador con los cambios que estáis pensando.
5. **Día 5. Decidir.** El plan por oleadas, con sus motivos, para quienes harán el trabajo.

## Qué contarle al responsable de seguridad

En corto: nada sale de vuestra red, no se cambia nada en ella y cada cifra dice de dónde sale. En largo, pregunta a pregunta: [seguridad y privacidad](security/faq.es.md).

## Qué no hace

No cambia configuraciones, no certifica el cumplimiento, no lee el contenido de las conexiones ni sustituye el criterio de un experto. Todavía no captura tráfico en directo. Sus tiempos son de un modelo, contrastado en laboratorio para TLS sobre TCP. Todavía no ha pasado una auditoría de seguridad externa; para decisiones importantes, planificad una. La lista completa: [Límites](../README.es.md#límites).

## Licencia y ayuda

Apache 2.0: libre para usar, cambiar y ejecutar dentro de vuestra organización, también con fines comerciales. Las preguntas y los resultados de pilotos son bienvenidos en [Discussions](https://github.com/rxberto/twinlock/discussions); las vulnerabilidades, en privado, por [SECURITY.md](../SECURITY.md).
