#!/usr/bin/env python3
"""Render the real output of a command as a terminal-style SVG for the README.

    uv run python scripts/terminal_svg.py docs/assets/scan-demo.svg -- \
        twinlock scan examples/office.pcapng

With --lines N, only the first N lines are drawn, followed by "...".

The text is the command's actual output, so the picture can always be
reproduced. PQ, CLASSICAL and UNKNOWN are coloured.
"""

import subprocess
import sys
from pathlib import Path
from xml.sax.saxutils import escape as xml_escape


def escape(text: str) -> str:
    """XML-escape, with non-breaking spaces so every renderer keeps the columns."""
    return xml_escape(text).replace(" ", "\u00a0")


COLOURS = {"PQ": "#3fb950", "CLASSICAL": "#f0883e", "UNKNOWN": "#d29922"}
FG, DIM, BG, BAR = "#e6edf3", "#8b949e", "#0d1117", "#161b22"
CHAR_W, LINE_H, PAD = 8.4, 19, 18


def render(command: list[str], output: str) -> str:
    lines = [f"$ {' '.join(command)}", *output.rstrip("\n").splitlines()]
    width = int(max(len(line) for line in lines) * CHAR_W + 2 * PAD)
    height = int(len(lines) * LINE_H + 2 * PAD + 28)
    label = xml_escape("Output of " + " ".join(command), {'"': "&quot;"})
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
        f'viewBox="0 0 {width} {height}" role="img" aria-label="{label}">',
        f'<rect width="{width}" height="{height}" rx="10" fill="{BG}"/>',
        f'<rect width="{width}" height="28" rx="10" fill="{BAR}"/>',
        f'<rect y="18" width="{width}" height="10" fill="{BAR}"/>',
        *(
            f'<circle cx="{18 + 20 * i}" cy="14" r="6" fill="{c}"/>'
            for i, c in enumerate(("#ff5f56", "#ffbd2e", "#27c93f"))
        ),
        '<g font-family="ui-monospace, SFMono-Regular, Menlo, Consolas, monospace" '
        f'font-size="14" fill="{FG}">',
    ]
    for n, line in enumerate(lines):
        y = 28 + PAD + (n + 1) * LINE_H - 5
        first, _, rest = line.partition(" ")
        if n == 0:
            parts.append(f'<text x="{PAD}" y="{y}" fill="{DIM}">{escape(line)}</text>')
        elif first in COLOURS:
            parts.append(
                f'<text x="{PAD}" y="{y}"><tspan fill="{COLOURS[first]}" font-weight="bold">'
                f"{escape(first)}</tspan>{escape(' ' + rest)}</text>"
            )
        elif line.startswith(" "):
            parts.append(f'<text x="{PAD}" y="{y}" fill="{DIM}">{escape(line)}</text>')
        else:
            parts.append(f'<text x="{PAD}" y="{y}">{escape(line)}</text>')
    parts += ["</g>", "</svg>"]
    return "\n".join(parts) + "\n"


def main() -> None:
    args = sys.argv[2:]
    keep = None
    if args[:1] == ["--lines"] and len(args) > 1 and args[1].isdigit():
        keep, args = int(args[1]), args[2:]
    if len(args) < 2 or args[0] != "--":
        sys.exit("usage: terminal_svg.py OUTPUT.svg [--lines N] -- COMMAND [ARGS...]")
    command = args[1:]
    output = subprocess.run(command, capture_output=True, text=True, check=True).stdout
    if keep is not None and len(output.splitlines()) > keep:  # the first lines, and a mark
        output = "\n".join([*output.splitlines()[:keep], "  ..."]) + "\n"
    Path(sys.argv[1]).write_text(render(command, output), encoding="utf-8")


if __name__ == "__main__":
    main()
