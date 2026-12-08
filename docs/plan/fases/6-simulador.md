# Fase 6. Simulador

**Objetivo:** responder "¿qué se rompe si cambio el cifrado?" con números que se puedan defender. Es el corazón de Twinlock.
**Roberto verá:** un botón "¿Y si lo cambio?" en la web que marca en el mapa lo que dejaría de funcionar y por qué.

## Antes de nada: prueba de una hora

Comprobar que en el CI (Ubuntu) se puede simular retardo y pérdidas con `tc netem` entre contenedores, y hacer conexiones reales con un OpenSSL 3.5 o superior. Si no se puede, usar un intermediario como Toxiproxy y anotar qué se pierde. De esto depende el diseño del resto.

## Qué construir

1. **Perfiles de enlace** en TOML: fibra, ADSL, wifi, 4G, 5G, satélite bajo (LEO), geoestacionario (GEO) e IoT por satélite. Retardo, velocidad, pérdidas y tamaño máximo de paquete, cada uno con su fuente.
2. **Cambios**: intercambio híbrido (ML-KEM-768), firmas ML-DSA-44/65/87, cadena completa o corta, con y sin certificado de cliente.
3. **Motor rápido**: fórmula por enlace, para toda la red en segundos. Tiempo de conexión (mediana y p95), bytes, probabilidad de fallo y causa. Debe contemplar:
   - viajes de ida y vuelta de TCP y TLS, y el viaje extra cuando la respuesta no cabe en la ventana inicial (10 segmentos);
   - reenvíos por pérdidas, peores en UDP/DTLS;
   - paquetes mayores que el máximo del enlace;
   - equipos intermedios que tiran saludos de más de un paquete;
   - el tiempo de espera máximo de cada equipo.
4. **Laboratorio**: conexiones reales con retardo y pérdidas simulados. Lento; sirve para comprobar el motor y calibrarlo.
5. **Salida**: `twinlock simulate` y la vista en la web, con funcionan, van más lentas y se rompen, y la causa de cada una.

## Criterios de aceptación

- [ ] En combinaciones que no se usaron para calibrar (al menos 8 perfiles por 4 cifrados), el error mediano del tiempo frente al laboratorio es del 15 % o menos. La tabla de errores se publica en `docs/`.
- [ ] Si el laboratorio no puede ejecutarse, sus pruebas aparecen como saltadas, no como pasadas.
- [ ] Toda cifra de la web y del informe dice si es medida, calculada o supuesta.
- [ ] El banco de ejemplo entero (200 máquinas) se simula en menos de 5 s.
- [ ] Más pérdidas o menos velocidad nunca dan mejor resultado (prueba de propiedades).
- [ ] Mismo escenario y misma semilla, mismo resultado.

## Cuidado con

- Afinar el motor hasta que coincida con el laboratorio y luego medir con esos mismos casos: separa calibración y examen desde el principio.
- En macOS el laboratorio va dentro de Docker o Colima; si da guerra, que solo corra en el CI.

## Fuera de esta fase

Órbitas (el satélite es aquí un enlace fijo) y aprendizaje automático.
