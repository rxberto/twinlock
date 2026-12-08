#!/bin/bash
# Stop: ningún turno termina con `make check` en rojo. No repite si nada ha cambiado desde el último verde.
cat >/dev/null
cd "${CLAUDE_PROJECT_DIR:-.}" || exit 0
grep -q '^check:' Makefile 2>/dev/null || exit 0
git rev-parse --git-dir >/dev/null 2>&1 || exit 0
huella=$( { git rev-parse HEAD; git diff HEAD; git ls-files -o --exclude-standard -z | xargs -0 cat; } 2>/dev/null </dev/null | git hash-object --stdin)
marca=$(git rev-parse --git-path twinlock-verde)
[ "$(cat "$marca" 2>/dev/null)" = "$huella" ] && exit 0
if salida=$(make -s check 2>&1); then
  echo "$huella" > "$marca"
  exit 0
fi
{ echo "make check falla. Últimas líneas:"; printf '%s\n' "$salida" | tail -n 40; } >&2
exit 2
