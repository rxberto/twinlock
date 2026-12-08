"""Serve the interface for the browser tests: the example bank plus a hostile name.

Builds a throwaway twin in a temporary folder, adds a probe whose server name is
HTML (web/e2e/data/hostile-probe.json), and runs `twinlock ui` on 127.0.0.1.
Usage: uv run python scripts/e2e_server.py PORT
"""

import sys
import tempfile
from pathlib import Path

from twinlock import cli

ROOT = Path(__file__).resolve().parent.parent
HOSTILE = ROOT / "web" / "e2e" / "data" / "hostile-probe.json"


def main() -> int:
    if len(sys.argv) != 2 or not sys.argv[1].isdigit():
        raise SystemExit("usage: e2e_server.py PORT")
    port = sys.argv[1]
    with tempfile.TemporaryDirectory(prefix="twinlock-e2e-") as folder:
        db = str(Path(folder) / "e2e.db")
        for args in (
            ["twin", "bench", "--db", db],
            ["twin", "import", "--db", db, str(HOSTILE)],
        ):
            if cli.main(args) != 0:
                raise SystemExit(f"could not prepare the twin: {' '.join(args)}")
        return cli.main(["ui", "--db", db, "--port", port, "--no-browser"])


if __name__ == "__main__":
    raise SystemExit(main())
