# Repo siempre presentable

El repo es el escaparate: quien entra debe entender en 10 segundos qué hace Twinlock y en un minuto, probarlo.

## Al cerrar cada fase

1. **README.** Actualiza lo que la fase haya cambiado: instalación, ejemplo y captura. Orden fijo: portada, una frase, captura o ejemplo real, instalación, cómo funciona, límites, estado, licencia. Máximo 150 líneas; lo demás va a `docs/`. Cada afirmación se puede reproducir con una orden.
2. **Tabla de estado.** `python3 scripts/repo_status.py` la regenera desde `ESTADO.md`. No la edites a mano.
3. **Imágenes.** Desde la fase 5, `make screenshots` las rehace en claro y oscuro. Míralas antes de subirlas.
4. **CHANGELOG.md.** Formato Keep a Changelog, escrito para quien usa el programa.
5. **Versión** en `pyproject.toml`: la que marca `ESTADO.md`.
6. **Ficha de GitHub**, si ha cambiado:

   `gh repo edit --description "Digital twin that predicts which network connections break when you migrate to post-quantum cryptography. Passive, local, open source." --add-topic post-quantum-cryptography --add-topic pqc --add-topic digital-twin --add-topic network-analysis --add-topic tls --add-topic ml-kem --add-topic cbom --add-topic cryptography --add-topic cybersecurity --add-topic satellite --add-topic python`

   Desde la fase 5, añade `--homepage` con la demo pública.

La imagen para redes (`docs/assets/social-preview.png`) la sube Roberto a mano en Settings > General > Social preview. Recuérdaselo en la fase 1.

## Tono

Inglés sencillo y concreto. Nada de "revolutionary", "seamless" ni adjetivos que no se puedan medir. Los límites se cuentan en el propio README: dan más confianza que las promesas.

## Publicar versión

Solo cuando el PR de la fase ya está en `main`:

1. `gh release create vX.Y.0 --target main --title "vX.Y.0: <nombre público>" --notes-file <notas>`, con las notas sacadas del CHANGELOG.
2. En `ESTADO.md`, ya en la rama de la fase nueva, la anterior pasa a "hecha". Ejecuta `python3 scripts/repo_status.py`.
