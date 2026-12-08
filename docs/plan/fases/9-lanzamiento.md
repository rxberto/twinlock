# Fase 9. Lanzamiento

**Objetivo:** que un desconocido lo instale, le sirva y se fíe.
**Roberto verá:** `uvx twinlock demo` funcionando en cualquier ordenador, y todo listo para anunciarlo.

## Qué construir

1. **Dureza**: pruebas con entradas hostiles durante una hora, captura de 1 GB, auditoría de dependencias y una revisión de seguridad completa del código.
2. **Publicación**: PyPI con Trusted Publishing (sin contraseñas guardadas), imagen Docker, versiones firmadas, y el inventario de software y de cifrado del propio Twinlock.
3. **Documentación** en español e inglés: primeros 5 minutos, cómo funciona, límites y preguntas de un responsable de seguridad ("¿qué sale de mi red?").
4. **Comparativa pública** con otras herramientas abiertas sobre nuestro banco de pruebas, reproducible con una orden y justa: también donde ganan ellas.
5. **Lanzamiento**: GIF de 30 segundos, borradores para LinkedIn y Hacker News, cinco incidencias fáciles para quien quiera colaborar, y una página para empresas con un caso de ejemplo. Son borradores: publica Roberto.

## Criterios de aceptación

- [ ] En un macOS y un Ubuntu limpios, de cero a ver el mapa de ejemplo en menos de 5 minutos, siguiendo solo el README.
- [ ] Una hora de entradas hostiles sin caídas.
- [ ] 1 GB de captura en menos de 10 minutos y 1 GB de memoria. Si no llega, aplicar la decisión 1: reescribir solo el lector.
- [ ] OpenSSF Scorecard de 7 o más.
- [ ] La revisión de seguridad no deja nada grave abierto.
- [ ] Todas las órdenes del README se ejecutan en el CI.

## Parada obligatoria

Publicar en PyPI y crear la versión 1.0 lo confirma Roberto: un nombre y una versión publicados no se pueden retirar del todo.

## Después de la 1.0

Con usuarios reales, decidir qué sería de pago: informes a medida, instalación en la empresa, soporte. El núcleo sigue siendo libre.
