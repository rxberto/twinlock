"""Compare Twinlock's TLS group table with the live IANA registry.

    uv run python tools/check_iana.py

Fails if a code we know has a different name at IANA, or if IANA lists a
post-quantum group (ML-KEM or Kyber) that Twinlock does not know yet.
Runs in CI; needs network access to www.iana.org.
"""

import csv
import io
import sys
import urllib.request

from twinlock.sensor.registry import TLS_GROUPS, Kind

URL = "https://www.iana.org/assignments/tls-parameters/tls-parameters-8.csv"
NOT_AT_IANA = {0xFE30, 0xFE31}  # private-use code points from early Kyber experiments


def _plain(name: str) -> str:
    """Compare names without IANA's "(OBSOLETE)" marks or case."""
    return name.lower().replace("(obsolete)", "").strip()


def main() -> int:
    with urllib.request.urlopen(URL, timeout=30) as response:
        rows = list(csv.DictReader(io.StringIO(response.read().decode("utf-8"))))
    iana: dict[int, str] = {}
    for row in rows:
        value = row["Value"].strip()
        if value.isdigit():
            iana[int(value)] = row["Description"].strip()
    problems = []
    for code, group in TLS_GROUPS.items():
        if code in NOT_AT_IANA:
            continue
        name = iana.get(code)
        if name is None:
            problems.append(f"0x{code:04x} {group.name}: not in the IANA registry")
        elif _plain(name) != _plain(group.name):
            problems.append(f"0x{code:04x}: IANA says {name!r}, Twinlock says {group.name!r}")
    for code, name in sorted(iana.items()):
        lowered = name.lower()
        if ("mlkem" in lowered or "kyber" in lowered) and code not in TLS_GROUPS:
            problems.append(f"0x{code:04x} {name}: post-quantum group missing from Twinlock")
    pq = sum(g.kind is not Kind.CLASSICAL for g in TLS_GROUPS.values())
    if problems:
        print("\n".join(problems))
        return 1
    print(f"IANA registry matches: {len(TLS_GROUPS)} groups checked, {pq} post-quantum.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
