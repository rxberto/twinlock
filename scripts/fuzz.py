"""Feed Twinlock hostile inputs for a while and report every crash or hang.

Every way in is fuzzed: captures (alone, into the inventory, the report, the
CBOM and the twin), probe files, every configuration file, the TLS and SSH
parsers, the agent's tools and the local API (every GET, and damaged captures dropped
on the page, the only write). Inputs start from the examples
and fixtures and are broken at random: flipped bits, cut-offs, junk, numbers
swapped for huge or odd ones, control characters, deep nesting.

A finding is any exception other than the one each way in documents for bad
input (a clean message to the user), a hang past its time limit, or an API
answer with status 500 or none in time. Findings are saved under fuzz-findings/ so they can be
replayed: `python scripts/fuzz.py --replay fuzz-findings/<file>`.

    uv run --locked python scripts/fuzz.py --minutes 60 [--seed 1]

The run is deterministic for a given seed and number of iterations.
"""

import argparse
import contextlib
import hashlib
import json
import random
import signal
import sys
import tempfile
import time
import traceback
from collections.abc import Callable, Iterator
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))

from support.scenarios import FIXTURES  # noqa: E402

from twinlock import bench  # noqa: E402
from twinlock.adapters import cbom, inventory_report  # noqa: E402
from twinlock.adapters.agent_tools import SPECS, ToolError, TwinTools  # noqa: E402
from twinlock.adapters.probe.output import ProbeFileError, from_json  # noqa: E402
from twinlock.adapters.protocols import ssh, tls  # noqa: E402
from twinlock.adapters.store.twin_db import Twin  # noqa: E402
from twinlock.core.learned import Correction, LearnedError  # noqa: E402
from twinlock.core.links import LinksError, default_links, parse_links  # noqa: E402
from twinlock.core.orbits import OrbitsError  # noqa: E402
from twinlock.core.orbits import parse as parse_orbits  # noqa: E402
from twinlock.core.priority import WeightsError, parse_weights  # noqa: E402
from twinlock.core.quantum import QuantumError, parse_network, parse_risk  # noqa: E402
from twinlock.core.targets import TargetError, parse_targets  # noqa: E402
from twinlock.core.twin import AliasError, parse_aliases  # noqa: E402
from twinlock.sources import SourceError, load, sightings  # noqa: E402

FINDINGS = ROOT / "fuzz-findings"
EXAMPLES = ROOT / "examples"
INTERESTING = [b"\x00", b"\xff", b"\x7f", b"\x80", b"\xff\xff", b"\x00\x00\x00\x00", b"\xff" * 4]
ODD_NUMBERS = ["0", "-1", "1e308", "-1e308", "nan", "inf", "99999999999999999999999",
               "0.0000000001", "2147483648", "-0", "1_000", "0x7fffffff"]  # fmt: skip
ODD_TEXT = ["‮", "\x00", "\x1b[31m", "<script>alert(1)</script>", "${jndi:x}", "../../etc",
            "퟿", "é", "﻿", "'\"", "\\", "\n\n[[x]]\n", "a" * 5000]  # fmt: skip


class HangError(Exception):
    pass


@contextlib.contextmanager
def limit(seconds: int) -> Iterator[None]:
    def boom(signum: int, frame: object) -> None:
        raise HangError(f"no answer in {seconds} s")

    old = signal.signal(signal.SIGALRM, boom)
    signal.alarm(seconds)
    try:
        yield
    finally:
        signal.alarm(0)
        signal.signal(signal.SIGALRM, old)


def mutate_bytes(data: bytes, rng: random.Random, corpus: list[bytes]) -> bytes:
    b = bytearray(data)
    for _ in range(rng.randint(1, 8)):
        op = rng.randrange(7)
        pos = rng.randrange(len(b) + 1) if b else 0
        if op == 0 and b:  # flip bits
            i = rng.randrange(len(b))
            b[i] ^= 1 << rng.randrange(8)
        elif op == 1 and b:  # interesting bytes
            v = rng.choice(INTERESTING)
            b[pos : pos + len(v)] = v
        elif op == 2:  # cut off
            del b[pos:]
        elif op == 3:  # junk
            b[pos:pos] = rng.randbytes(rng.randint(1, 64))
        elif op == 4 and b:  # repeat a region
            n = rng.randint(1, 256)
            b[pos:pos] = b[pos : pos + n] * rng.randint(2, 50)
        elif op == 5 and corpus:  # splice with another seed
            other = rng.choice(corpus)
            cut = rng.randrange(len(other) + 1)
            b[pos:] = other[cut:]
        elif op == 6 and len(b) > 1:  # delete a region
            del b[pos : pos + rng.randint(1, 64)]
    return bytes(b[: 8 * 1024 * 1024])


def mutate_text(text: str, rng: random.Random, corpus: list[bytes]) -> str:
    if rng.random() < 0.3:
        return mutate_bytes(text.encode(), rng, corpus).decode("utf-8", "replace")
    words = text.split(" ")
    for _ in range(rng.randint(1, 6)):
        i = rng.randrange(len(words))
        op = rng.randrange(5)
        if op == 0:
            words[i] = rng.choice(ODD_NUMBERS)
        elif op == 1:
            words[i] = words[i] + rng.choice(ODD_TEXT)
        elif op == 2:
            words.insert(i, "[" * rng.randint(1, 300) + "]" * rng.randint(0, 300))
        elif op == 3:
            del words[i]
            if not words:
                words = [""]
        else:
            words[i] = words[rng.randrange(len(words))]
    return " ".join(words)


@dataclass
class Target:
    name: str
    seeds: list[bytes]
    run: Callable[[bytes, Path], None]
    allowed: tuple[type[BaseException], ...]
    text: bool = False
    seconds: int = 10
    weight: int = 1
    tried: int = 0
    found: list[str] = field(default_factory=list)


def _file(folder: Path, name: str, data: bytes) -> Path:
    path = folder / name
    path.write_bytes(data)
    return path


def run_capture(data: bytes, folder: Path) -> None:
    path = _file(folder, "x.pcapng" if data[:4] == b"\x0a\x0d\x0d\x0a" else "x.pcap", data)
    inventory = load([path])  # scan, then the inventory
    inventory_report.to_html(inventory_report.build(inventory))
    inventory_report.to_markdown(inventory_report.build(inventory))
    cbom.to_json(inventory)


def run_twin(data: bytes, folder: Path) -> None:
    path = _file(folder, "x.pcap" if data[:4] != b"\x0a\x0d\x0d\x0a" else "x.pcapng", data)
    seen = sightings([path], at=datetime(2026, 11, 1, tzinfo=UTC))
    db = folder / "twin.db"
    db.unlink(missing_ok=True)
    aliases = parse_aliases(bench.ALIASES)
    with Twin(db, aliases) as twin:
        twin.add(seen)
    tools = TwinTools(db, aliases)
    for spec in SPECS:
        with contextlib.suppress(ToolError):
            tools.call(spec.name, {})


def run_probe(data: bytes, folder: Path) -> None:
    from_json(data.decode("utf-8", "replace"))
    load([_file(folder, "x.json", data)])


def run_tls_client(data: bytes, folder: Path) -> None:
    tls.parse_client_hello(data)


def run_tls_server(data: bytes, folder: Path) -> None:
    tls.parse_server_hello(data)
    tls.parse_server_key_exchange_curve(data)


def run_ssh(data: bytes, folder: Path) -> None:
    ssh.parse(data)


def run_learned(data: bytes, folder: Path) -> None:
    try:
        obj = json.loads(data)
    except (ValueError, RecursionError):
        return
    c = Correction.from_json(obj)
    for profile in default_links().profiles.values():
        c.factor(profile, 3000, 9000)


def text_runner(fn: Callable[[str], object]) -> Callable[[bytes, Path], None]:
    def run(data: bytes, folder: Path) -> None:
        fn(data.decode("utf-8", "replace"))

    return run


def tool_args(rng: random.Random) -> dict[str, Any]:
    values: list[Any] = [None, True, -1, 0, 10**30, 1.5, float("nan"), "", "x" * 10000,
                         "2026-10-01", "9999-99-99", "../", [], {}, ["a"], {"a": 1}]  # fmt: skip
    keys = ["limit", "state", "name", "service", "change", "budget", "from", "to", "date",
            "client_cert", "since", "until", "profile", "x"]  # fmt: skip
    return {rng.choice(keys): rng.choice(values) for _ in range(rng.randint(0, 4))}


def targets() -> list[Target]:
    captures = sorted(
        p.read_bytes() for p in FIXTURES.iterdir() if p.suffix in (".pcap", ".pcapng")
    )
    captures += [(EXAMPLES / "office.pcapng").read_bytes()]
    hellos = [body for c in captures[:20] for body in _hellos(c)]
    t = (EXAMPLES / "targets.toml").read_bytes()
    return [
        Target("capture", captures, run_capture, (SourceError,), seconds=20, weight=6),
        Target("twin", captures, run_twin, (SourceError,), seconds=30, weight=2),
        Target("probe file", [(EXAMPLES / "probe.json").read_bytes()], run_probe,
               (ProbeFileError, SourceError), text=True, weight=2),
        Target("tls client hello", hellos or [b"\x03\x03" + b"\x00" * 40], run_tls_client,
               (tls.MalformedError,), weight=2),
        Target("tls server hello", hellos or [b"\x03\x03" + b"\x00" * 40], run_tls_server,
               (tls.MalformedError,), weight=2),
        Target("ssh", [b"SSH-2.0-OpenSSH_9.9\r\n" + bytes(64)], run_ssh, (), weight=1),
        Target("aliases", [(EXAMPLES / "aliases.toml").read_bytes(), bench.ALIASES.encode()],
               text_runner(parse_aliases), (AliasError,), text=True, weight=2),
        Target("targets", [t], text_runner(parse_targets), (TargetError,), text=True),
        Target("links", [(EXAMPLES / "links.toml").read_bytes()], text_runner(parse_links),
               (LinksError,), text=True),
        Target("weights", [(EXAMPLES / "weights.toml").read_bytes()],
               text_runner(parse_weights), (WeightsError,), text=True),
        Target("quantum risk", [(EXAMPLES / "quantum.toml").read_bytes()],
               text_runner(parse_risk), (QuantumError,), text=True),
        Target("qkd network", [(EXAMPLES / "qkd-metro.toml").read_bytes()],
               text_runner(parse_network), (QuantumError,), text=True),
        Target("orbits", _orbit_seeds(), text_runner(parse_orbits), (OrbitsError,), text=True),
        Target("learned model", [_learned_seed()], run_learned, (LearnedError,), text=True),
    ]  # fmt: skip


def _hellos(capture: bytes) -> list[bytes]:
    """Handshake message bodies found in a capture (type 1 or 2, TLS record 0x16)."""
    out: list[bytes] = []
    start = 0
    while (i := capture.find(b"\x16\x03", start)) != -1 and len(out) < 4:
        body = capture[i + 9 : i + 5 + int.from_bytes(capture[i + 3 : i + 5], "big")]
        if capture[i + 5 : i + 6] in (b"\x01", b"\x02") and body:
            out.append(body)
        start = i + 1
    return out


def _orbit_seeds() -> list[bytes]:
    folder = ROOT / "src" / "twinlock" / "data"
    return [
        p.read_bytes()[:20000]
        for p in sorted(folder.rglob("*"))
        if p.suffix in (".json", ".tle", ".txt") and "orbit" in str(p).lower()
    ] or [b"[]"]


def _learned_seed() -> bytes:
    return (ROOT / "src" / "twinlock" / "data" / "learning" / "model.json").read_bytes()


API_ORIGIN = "http://127.0.0.1:8765"


def api_round(
    rng: random.Random, client: Any, routes: list[str], captures: list[bytes]
) -> str | None:
    """One request: a GET with random parameters, or a damaged capture dropped on
    the page (POST /api/v1/scan, the only write). A 5xx or a hang is a finding."""
    try:
        with limit(20):
            if rng.random() < 0.3:
                body = mutate_bytes(rng.choice(captures), rng, captures)
                what = f"POST /api/v1/scan ({len(body)} bytes)"
                headers = {"X-Twinlock-Request": "scan", "Origin": API_ORIGIN}
                r = client.post("/api/v1/scan", content=body, headers=headers)
            else:
                route = rng.choice(routes)
                params = {k: str(v) for k, v in tool_args(rng).items()}
                what = f"GET {route} {params}"
                r = client.get(route, params=params)
    except HangError:
        return f"{what}: no answer in 20 s"
    if r.status_code >= 500:
        return f"{what} -> {r.status_code}"
    return None


def save(target: str, data: bytes, error: str) -> str:
    FINDINGS.mkdir(exist_ok=True)
    digest = hashlib.sha256(data).hexdigest()[:16]
    stem = f"{target.replace(' ', '-')}-{digest}"
    (FINDINGS / f"{stem}.bin").write_bytes(data)
    (FINDINGS / f"{stem}.txt").write_text(error, encoding="utf-8")
    return stem


def one(t: Target, data: bytes, folder: Path) -> str | None:
    try:
        with limit(t.seconds):
            t.run(data, folder)
    except t.allowed:
        return None
    except Exception:  # every other exception is a finding
        return traceback.format_exc(limit=12)
    return None


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--minutes", type=float, default=1.0)
    parser.add_argument("--seed", type=int, default=1)
    parser.add_argument("--replay", type=Path, help="run one saved finding again")
    args = parser.parse_args()
    sys.setrecursionlimit(10_000)
    all_targets = targets()
    if args.replay:
        name = args.replay.stem.rsplit("-", 1)[0].replace("-", " ")
        t = next(x for x in all_targets if x.name == name)
        with tempfile.TemporaryDirectory() as replay_dir:
            error = one(t, args.replay.read_bytes(), Path(replay_dir))
        print(error or "No longer fails.")
        return 1 if error else 0

    from fastapi.testclient import TestClient

    from twinlock.adapters import api
    from twinlock.twin_cli import scan_to_json

    rng = random.Random(args.seed)  # noqa: S311 (reproducible test inputs, not secrets)
    deck = [t for t in all_targets for _ in range(t.weight)]
    api_tried, api_found = 0, []
    end = time.monotonic() + args.minutes * 60
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp)
        db = folder / "bank.db"
        with Twin(db, parse_aliases(bench.ALIASES)) as twin:
            twin.add([*bench.generate(1), *bench.generate(2)])
        app_under_test = api.create_app(db, parse_aliases(bench.ALIASES), port=8765,
                                        scanner=scan_to_json)  # fmt: skip
        client = TestClient(app_under_test, base_url=API_ORIGIN)
        capture_seeds = next(t for t in all_targets if t.name == "capture").seeds
        app: Any = client.app
        routes = [r.path for r in app.routes if getattr(r, "methods", None) == {"GET"}
                  and r.path.startswith("/api/")]  # fmt: skip
        n = 0
        while time.monotonic() < end:
            n += 1
            if n % 10 == 0:
                api_tried += 1
                if (bad := api_round(rng, client, routes, capture_seeds)) is not None:
                    api_found.append(bad)
                    print(f"FINDING in local API: {bad[:200]}", flush=True)
                continue
            t = rng.choice(deck)
            seed = rng.choice(t.seeds)
            if t.text:
                data = mutate_text(seed.decode("utf-8", "replace"), rng, t.seeds).encode()
            else:
                data = mutate_bytes(seed, rng, t.seeds)
            t.tried += 1
            if (error := one(t, data, folder)) is not None:
                t.found.append(save(t.name, data, error))
                print(f"FINDING in {t.name}: {error.strip().splitlines()[-1][:200]}", flush=True)
    total = sum(len(t.found) for t in all_targets) + len(api_found)
    print(f"\n{args.minutes:g} minutes, seed {args.seed}:")
    for t in all_targets:
        print(f"  {t.name:18} {t.tried:8} inputs  {len(t.found)} findings")
    print(
        f"  {'local API':18} {api_tried:8} requests {len(api_found)} with status 500 or no answer"
    )
    for bad in api_found[:10]:
        print(f"    {bad}")
    print(f"{total} findings" + (f" (saved in {FINDINGS})" if total else ""))
    return 1 if total else 0


if __name__ == "__main__":
    sys.exit(main())
