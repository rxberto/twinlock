#!/usr/bin/env python3
"""Write the example bank as static files for the public demo (no server).

    uv run python scripts/web_demo_data.py web/public/demo

Every file is what the local API answers for the example bank, so the demo
and `twinlock ui` show the same thing. Only synthetic data: .example names
and documentation addresses.
"""

import json
import sys
import tempfile
from datetime import timedelta
from pathlib import Path

from fastapi.testclient import TestClient

from twinlock import bench
from twinlock.adapters.api import create_app
from twinlock.adapters.store.twin_db import Twin
from twinlock.core.simulate import PRESETS
from twinlock.core.twin import parse_aliases

FILES = {
    "summary.json": "/api/v1/summary",
    "machines.json": "/api/v1/machines",
    "services.json": "/api/v1/services",
    "links.json": "/api/v1/links",
    "priorities.json": "/api/v1/priorities?top=1000",
}

DEMO_DAY = "2026-12-08"  # as DEMO_DAY in web/src/data.ts


def write(out: Path) -> None:
    out.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as folder:
        db = Path(folder) / "bank.db"
        with Twin(db, parse_aliases(bench.ALIASES)) as twin:
            for month in (1, 2):
                twin.add(bench.generate(month))
            latest = twin.latest()
        if latest is None:
            raise SystemExit("the example bank is empty")
        client = TestClient(create_app(db), base_url="http://127.0.0.1")
        for name, url in FILES.items():
            data = client.get(url).raise_for_status().json()
            (out / name).write_text(json.dumps(data, indent=1, sort_keys=True) + "\n", "utf-8")
        since = (latest - timedelta(days=30)).isoformat()
        changes = client.get("/api/v1/changes", params={"since": since}).raise_for_status()
        (out / "changes.json").write_text(
            json.dumps(changes.json(), indent=1, sort_keys=True) + "\n", "utf-8"
        )
        for change in PRESETS:  # what the "what if" page asks for, every combination
            for cert in (0, 1):
                for split in (0, 1):
                    params = {"change": change, "client_cert": str(bool(cert)).lower(),
                              "split_hellos_dropped": str(bool(split)).lower()}  # fmt: skip
                    sim = client.get("/api/v1/simulate", params=params).raise_for_status()
                    (out / f"simulate-{change}-{cert}-{split}.json").write_text(
                        json.dumps(sim.json(), separators=(",", ":"), sort_keys=True) + "\n",
                        "utf-8",
                    )
        # The satellite page: the day the stored orbits were downloaded.
        places = TestClient(create_app(db, parse_aliases(bench.ALIASES)),
                            base_url="http://127.0.0.1")  # fmt: skip
        for change in PRESETS:
            for cert in (0, 1):
                params = {"change": change, "client_cert": str(bool(cert)).lower(),
                          "day": DEMO_DAY}  # fmt: skip
                sat = places.get("/api/v1/satellite", params=params).raise_for_status()
                (out / f"satellite-{change}-{cert}.json").write_text(
                    json.dumps(sat.json(), separators=(",", ":"), sort_keys=True) + "\n", "utf-8"
                )
        report = client.get("/api/v1/report").raise_for_status()
        (out / "report.html").write_text(report.text, "utf-8")
        markdown = client.get("/api/v1/report", params={"format": "md"}).raise_for_status()
        (out / "report.md").write_text(markdown.text, "utf-8")


if __name__ == "__main__":
    write(Path(sys.argv[1] if len(sys.argv) > 1 else "web/public/demo"))
