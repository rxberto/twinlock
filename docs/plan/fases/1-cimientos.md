# Fase 1. Cimientos

**Objetivo:** un repo público que da gusto abrir, donde cada cambio se comprueba solo.
**Roberto verá:** la página del repo en GitHub, con portada, descripción y las pruebas en verde.

## Qué construir

1. **Paquete Python** `twinlock` con disposición `src/`, gestionado con `uv`. Orden `twinlock` (Typer o argparse) con `--version` y `--help`. Python 3.12 o superior.
2. **Makefile** (compatible con el make 3.81 de macOS), con salida silenciosa si todo va bien:
   - `setup`: instala todo en una máquina limpia.
   - `check`: ruff (estilo y formato), mypy estricto, pytest sin las pruebas lentas.
   - `fix`: arregla estilo y formato.
   - `test-all`: todo, incluidas las lentas.
   - `demo`: de momento, imprime la versión.
3. **CI en GitHub Actions**: `make setup && make test-all` en Ubuntu y macOS; `python3 scripts/repo_status.py --check`; CodeQL; Dependabot semanal agrupado. Acciones fijadas por SHA y permisos mínimos.
4. **Comunidad**: `CONTRIBUTING.md` (cómo montar, probar y proponer, en una página), `SECURITY.md` con avisos privados de GitHub, código de conducta, plantillas de incidencias (error y propuesta), `CITATION.cff`.
5. **Ficha de GitHub**: descripción y temas (`repo.md`), Discussions activadas, avisos de seguridad privados, y una regla en `main` que exija PR y CI verde con **cero aprobaciones**: GitHub no deja aprobar el PR propio y Roberto trabaja solo.

El README, la portada, la licencia y `scripts/repo_status.py` ya vienen hechos. Revísalos y ajústalos, sin rehacerlos.

## Criterios de aceptación

- [ ] En un clon limpio, `make setup && make check` termina bien en menos de 2 minutos.
- [ ] `uv run twinlock --version` imprime `0.1.0`.
- [ ] CI verde en Ubuntu y macOS.
- [ ] `make check` falla de verdad: introduce un error de tipos, comprueba que se pone rojo y deshazlo.
- [ ] `gh repo view --json description,repositoryTopics,licenseInfo,visibility` muestra la ficha completa y Apache 2.0.
- [ ] `python3 scripts/repo_status.py --check` pasa, y falla si se edita la tabla a mano.

## Cuidado con

- Crear el repo en la cuenta personal de Roberto, no en una organización de trabajo.
- No añadir herramientas "por si acaso": cada una es mantenimiento.

## Fuera de esta fase

Cualquier lectura de capturas.
