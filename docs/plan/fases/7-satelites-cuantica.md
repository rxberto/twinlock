# Fase 7. Satélites y cuántica

**Objetivo:** lo que hace único a Twinlock: enlaces por satélite que cambian con el tiempo, y enlaces protegidos con física cuántica.
**Roberto verá:** un cajero conectado por satélite en el mapa, con las horas del día en que la migración funcionaría y en las que no.

## Qué construir

**Satélites**

1. **Geoestacionario**: distancia y retardo reales según dónde esté la antena y la posición orbital.
2. **Órbita baja**: con elementos orbitales públicos (CelesTrak, guardados en local y respetando sus límites) y la biblioteca `sgp4` o `skyfield`: cuándo pasa el satélite, cuánto dura el paso y cómo varía el retardo.
3. **IoT por satélite**: enlaces muy lentos. Si el saludo no cabe en el paso, la conexión falla.
4. **Remedios**: comparar reanudar sesión, comprimir certificados, cadena corta y mantener la conexión abierta. Recomendar el más barato que funcione.

**Cuántica**, dos cosas distintas que no hay que mezclar

5. **Riesgo de "guardar hoy, descifrar mañana"**: desigualdad de Mosca por tipo de dato (años que debe seguir secreto + años que cuesta migrar, frente a años hasta un ordenador cuántico capaz). Los años los pone el usuario, con escenarios y sus fuentes; Twinlock no predice la fecha.
6. **Reparto cuántico de claves (QKD)** como tipo de enlace: ritmo de claves según la distancia por fibra y por satélite, y un servidor de claves simulado con la interfaz ETSI GS QKD 014. Con un escenario metropolitano de ejemplo inspirado en redes como MadQCI, sin inventar ubicaciones reales.

## Criterios de aceptación

- [ ] Las posiciones orbitales coinciden con los vectores de prueba oficiales de SGP4.
- [ ] El retardo geoestacionario desde Madrid coincide con el cálculo a mano documentado en la prueba.
- [ ] El modelo de QKD reproduce una curva publicada, citada, con el margen que se indique.
- [ ] El cajero de ejemplo tiene al menos una hora en que funciona y otra en que no, y la web explica por qué.
- [ ] Todo funciona sin internet con los datos guardados.
- [ ] `docs/quantum.md` explica en una página, para no expertos, la diferencia entre postcuántico y cuántico, y las reservas de las agencias de seguridad sobre QKD.

## Cuidado con

- Los elementos orbitales caducan en días: mostrar su fecha y avisar si son viejos.

## Fuera de esta fase

Recibir o analizar señales de satélites. Escuchar comunicaciones ajenas es ilegal y no es el producto.
