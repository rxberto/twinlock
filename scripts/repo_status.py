#!/usr/bin/env python3
"""Keep the status tables in README.md and README.es.md in step with docs/plan/ESTADO.md.

python3 scripts/repo_status.py          rewrite the tables
python3 scripts/repo_status.py --check  fail if any is out of date (used in CI)
"""

import sys
from pathlib import Path
from typing import NamedTuple

ROOT = Path(__file__).resolve().parent.parent
PLAN = ROOT / "docs" / "plan" / "ESTADO.md"
START, END = "<!-- status:start -->", "<!-- status:end -->"
STATES = ("pendiente", "en curso", "en revisión", "hecha")


class Language(NamedTuple):
    use_spanish_name: bool  # ESTADO.md has a Spanish name column and a public (English) one
    states: dict[str, str]
    summary: str
    header: str


LANGUAGES = {
    "README.md": Language(
        use_spanish_name=False,
        states=dict(zip(STATES, ("Planned", "In progress", "In review", "Done"), strict=True)),
        summary="**{done} of {total} milestones done.**",
        header="| Version | Milestone | Status |",
    ),
    "README.es.md": Language(
        use_spanish_name=True,
        states=dict(zip(STATES, ("Pendiente", "En curso", "En revisión", "Hecha"), strict=True)),
        summary="**{done} de {total} fases hechas.**",
        header="| Versión | Fase | Estado |",
    ),
}

Row = tuple[str, str, str, str]  # version, Spanish name, public name, state (Spanish key)


def milestones() -> list[Row]:
    rows = []
    for line in PLAN.read_text(encoding="utf-8").splitlines():
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if len(cells) == 5 and cells[0].isdigit():
            state = cells[3].lower()
            if state not in STATES:
                sys.exit(
                    f"ESTADO.md, fase {cells[0]}: estado desconocido '{cells[3]}'. "
                    f"Usa: {', '.join(STATES)}."
                )
            rows.append((cells[4], cells[1], cells[2], state))
    if not rows:
        sys.exit("ESTADO.md: no encuentro la tabla de fases.")
    return rows


def table(rows: list[Row], readme: str) -> str:
    lang = LANGUAGES[readme]
    done = sum(1 for r in rows if r[3] == "hecha")
    lines = [lang.summary.format(done=done, total=len(rows)), "", lang.header, "|---|---|---|"]
    for version, name_es, name_en, state in rows:
        name = name_es if lang.use_spanish_name else name_en
        label = lang.states[state] if state == "pendiente" else f"**{lang.states[state]}**"
        lines.append(f"| {version} | {name} | {label} |")
    return "\n".join(lines)


def main() -> None:
    rows = milestones()
    stale = []
    for readme in LANGUAGES:
        path = ROOT / readme
        old = path.read_text(encoding="utf-8")
        if START not in old or END not in old:
            sys.exit(f"{readme}: faltan las marcas {START} y {END}.")
        block = f"{START}\n{table(rows, readme)}\n{END}"
        before, _, rest = old.partition(START)
        _, _, after = rest.partition(END)
        new = before + block + after
        if new == old:
            continue
        stale.append(readme)
        if "--check" not in sys.argv[1:]:
            path.write_text(new, encoding="utf-8")
    if stale and "--check" in sys.argv[1:]:
        sys.exit(
            f"The status table in {' and '.join(stale)} is out of date. "
            "Run: python3 scripts/repo_status.py"
        )


if __name__ == "__main__":
    main()
