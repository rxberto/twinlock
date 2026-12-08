#!/bin/bash
# PreToolUse (Bash): una vez publicado el repo, en main no se hacen commits.
orden=$(python3 -c 'import json,sys; print(json.load(sys.stdin).get("tool_input",{}).get("command",""))' 2>/dev/null)
case "$orden" in *"git commit"*) ;; *) exit 0 ;; esac
cd "${CLAUDE_PROJECT_DIR:-.}" || exit 0
[ "$(git branch --show-current 2>/dev/null)" = main ] || exit 0
git rev-parse -q --verify origin/main >/dev/null 2>&1 || exit 0
echo "Estás en main. Crea antes la rama de la fase, en una orden aparte: git switch -c fase-N-nombre" >&2
exit 2
