# Fase 5. Interfaz

**Objetivo:** que alguien que no sabe de cifrado entienda en un minuto cómo está su red.
**Roberto verá:** una web con el mapa, y una demo pública que puede abrir desde el móvil y enseñar.

## Qué construir

1. **Web** en `web/` con React, TypeScript estricto y Vite. La sirve `twinlock ui`, que abre el navegador. Tipos generados desde el OpenAPI.
2. **Demo pública** en GitHub Pages con el banco de ejemplo y sin servidor.
3. **Pantallas**:
   - **Mapa**: la red dibujada, cada conexión con su candado. Arriba, la conclusión en una frase: "De 214 conexiones, 61 necesitan candado nuevo". Filtrar, buscar y acercar.
   - **Conexiones**: la misma información en tabla, ordenable.
   - **Ficha**: qué pasa con esta conexión, quién frena el cambio y qué hacer, en lenguaje llano; el detalle técnico, desplegable.
   - **Abrir captura**: arrastrar un archivo.
   - **Informe**: ver y descargar.
4. **Idiomas**: español e inglés, según el navegador.
5. **Capturas automáticas** para el README, en claro y oscuro: `make screenshots`.

## Diseño

- El mapa es el protagonista: ocupa la primera pantalla. Nada de rejillas de tarjetas con números.
- Los estados se distinguen por forma además de por color: candado cerrado, abierto y con interrogación.
- Paleta de la portada (`docs/assets`), en claro y oscuro.
- En el móvil manda la lista y el mapa va debajo: un grafo de 200 nodos no se maneja con el pulgar.
- Antes de programar, dibuja dos direcciones distintas del mapa, elige una y explica por qué en el PR.

## Criterios de aceptación

- [ ] Playwright, en escritorio y a 390 px: abrir la demo, leer la conclusión, entrar en una conexión por cambiar, entender el motivo y descargar el informe.
- [ ] Arrastrar una captura de prueba muestra el resultado correcto; una corrupta, un error comprensible.
- [ ] Sin fallos serios de accesibilidad (axe) y manejable solo con teclado.
- [ ] Un nombre de servidor con HTML dentro se ve como texto.
- [ ] La web no hace ninguna petición fuera de la máquina: prueba que las cuenta.
- [ ] El mapa con 500 nodos se mueve con fluidez en un portátil normal.
- [ ] La demo pública carga y el README la enlaza con capturas nuevas.

## Prueba de Roberto

Enseñar la demo desde el móvil a alguien que no sea técnico y pedirle que explique qué ve. Si no sabe, la fase no está lista.

## Parada obligatoria

Antes de la fase 6, que al menos una persona ajena al proyecto lo haya probado con su propia captura. Anotar en `ESTADO.md` qué no entendió.
