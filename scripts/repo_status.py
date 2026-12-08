#!/usr/bin/env python3
"""Keep the status table in README.md in step with docs/plan/ESTADO.md.

python3 scripts/repo_status.py          rewrite the table
python3 scripts/repo_status.py --check  fail if it is out of date (used in CI)
"""

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PLAN = ROOT / "docs" / "plan" / "ESTADO.md"
README = ROOT / "README.md"
START, END = "<!-- status:start -->", "<!-- status:end -->"
STATES = {"pendiente": "Planned", "en curso": "In progress", "en revisión": "In review", "hecha": "Done"}


def milestones() -> list[tuple[str, str, str]]:
    rows = []
    for line in PLAN.read_text(encoding="utf-8").splitlines():
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if len(cells) == 5 and cells[0].isdigit():
            state = cells[3].lower()
            if state not in STATES:
                sys.exit(f"ESTADO.md, fase {cells[0]}: estado desconocido '{cells[3]}'. Usa: {', '.join(STATES)}.")
            rows.append((cells[4], cells[2], STATES[state]))
    if not rows:
        sys.exit("ESTADO.md: no encuentro la tabla de fases.")
    return rows


def table(rows: list[tuple[str, str, str]]) -> str:
    done = sum(1 for r in rows if r[2] == "Done")
    lines = [f"**{done} of {len(rows)} milestones done.**", "", "| Version | Milestone | Status |", "|---|---|---|"]
    lines += [f"| {version} | {name} | {'**' + state + '**' if state != 'Planned' else state} |" for version, name, state in rows]
    return "\n".join(lines)


def main() -> None:
    old = README.read_text(encoding="utf-8")
    if START not in old or END not in old:
        sys.exit(f"README.md: faltan las marcas {START} y {END}.")
    block = f"{START}\n{table(milestones())}\n{END}"
    new = re.sub(re.escape(START) + r".*?" + re.escape(END), lambda _: block, old, flags=re.DOTALL)
    if new == old:
        return
    if "--check" in sys.argv[1:]:
        sys.exit("The status table in README.md is out of date. Run: python3 scripts/repo_status.py")
    README.write_text(new, encoding="utf-8")


if __name__ == "__main__":
    main()
