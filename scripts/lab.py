"""Run the simulator's lab: real TLS connections between two containers whose
links are slowed down with Linux netem (tools/lab), and save what was measured.

Two separate sets, never mixed (docs/simulator/README.md):
- calibration: made-up links, used only to fit the model's few constants;
- exam: the link profiles of examples/links.toml, used only to check it.

Usage: uv run python scripts/lab.py [--set calibration|exam|all] [--reps N] [-o FILE]
Needs Docker. Writes docs/simulator/lab.json by default.
"""

import argparse
import json
import platform
import shutil
import subprocess
import sys
import time
from datetime import UTC, datetime
from pathlib import Path

from twinlock.core.links import Profile, Value, default_links
from twinlock.core.simulate import PRESETS, TODAY, Change

ROOT = Path(__file__).resolve().parent.parent
IMAGE = "twinlock-lab"
NETWORK = "twinlock-lab"
SERVER = "twinlock-lab-server"

EXAM_PROFILES = ["fibre", "adsl", "internet", "4g", "5g", "leo", "geo", "iot_satellite"]
EXAM_CHANGES = {
    "today": TODAY,
    "hybrid": PRESETS["hybrid"],
    "hybrid-mldsa44": PRESETS["hybrid-mldsa44"],
    "hybrid-mldsa87-full-client": Change("x25519mlkem768", "ml-dsa-87", "full", True),
}
# Made-up links, unlike any profile of the exam, to fit the constants.
CALIBRATION_PROFILES = {
    "cal-near": dict(rtt_ms=20, down_mbps=50, up_mbps=50, loss=0.0, mtu=1500),
    "cal-far": dict(rtt_ms=250, down_mbps=5, up_mbps=2, loss=0.0, mtu=1500),
    "cal-narrow": dict(rtt_ms=80, down_mbps=1, up_mbps=0.5, loss=0.0, mtu=1280),
    "cal-lossy": dict(rtt_ms=60, down_mbps=20, up_mbps=5, loss=0.01, mtu=1400),
}
CALIBRATION_CHANGES = {
    "today": TODAY,
    "hybrid-mldsa65": PRESETS["hybrid-mldsa65"],
    "hybrid-mldsa65-full": Change("x25519mlkem768", "ml-dsa-65", "full"),
    "x25519-mldsa44-client": Change("x25519", "ml-dsa-44", "short", True),
}


def spec(change: Change) -> str:
    return f"{change.kem}:{change.signature}:{change.chain}:{'yes' if change.client_cert else 'no'}"


DOCKER = shutil.which("docker") or "docker"


def docker(*args: str, check: bool = True) -> str:
    done = subprocess.run([DOCKER, *args], capture_output=True, text=True, check=False)
    if check and done.returncode != 0:
        raise SystemExit(f"docker {' '.join(args)} failed:\n{done.stderr.strip()}")
    return done.stdout


def netem(delay_ms: float, mbps: float, loss: float) -> str:
    rate = f"{mbps * 1000:.0f}kbit"
    return f"netem delay {delay_ms:.1f}ms rate {rate} loss {loss * 100:.3f}% limit 10000"


def shape(container: str, profile: Profile, mbps: float) -> None:
    rule = netem(profile.rtt_ms.value / 2, mbps, profile.loss.value)
    docker(
        "exec",
        container,
        "sh",
        "-c",
        f"ip link set eth0 mtu {int(profile.mtu.value)} && tc qdisc replace dev eth0 root {rule}",
    )


def made_up(name: str, numbers: dict[str, float]) -> Profile:
    def v(x: float) -> Value:
        return Value(float(x), "assumed", "calibration link")

    return Profile(name, "calibration link", **{k: v(x) for k, x in numbers.items()})


def measure(profile: Profile, changes: dict[str, Change], reps: int) -> list[dict[str, object]]:
    client = f"{SERVER}-client"
    docker("rm", "-f", client, check=False)
    docker(
        "run",
        "-d",
        "--name",
        client,
        "--network",
        NETWORK,
        "--cap-add",
        "NET_ADMIN",
        "--entrypoint",
        "sleep",
        IMAGE,
        "infinity",
    )
    try:
        shape(SERVER, profile, profile.down_mbps.value)
        shape(client, profile, profile.up_mbps.value)
        out = docker(
            "exec", client, "lab", "client", SERVER, str(reps), *(spec(c) for c in changes.values())
        )
    finally:
        docker("rm", "-f", client, check=False)
    rows = json.loads(out)
    names = {spec(c): n for n, c in changes.items()}
    return [
        {
            "profile": profile.name,
            "change": names[r["spec"]],
            "spec": r["spec"],
            "median_ms": r["median_ms"],
            "times_ms": r["times_ms"],
            "failures": r["failures"],
            "bytes_up": r["bytes_up"],
            "bytes_down": r["bytes_down"],
        }
        for r in rows
    ]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--set", choices=["calibration", "exam", "all"], default="all")
    parser.add_argument("--reps", type=int, default=15)
    parser.add_argument("--profiles", nargs="*", help="only these exam profiles")
    parser.add_argument("-o", "--output", type=Path, default=ROOT / "docs/simulator/lab.json")
    args = parser.parse_args()
    if shutil.which("docker") is None:
        print("Docker is not installed: the lab cannot run.", file=sys.stderr)
        return 2
    started = time.monotonic()
    docker("build", "-q", "-t", IMAGE, str(ROOT / "tools/lab"))
    docker("network", "create", NETWORK, check=False)
    docker("rm", "-f", SERVER, check=False)
    docker(
        "run",
        "-d",
        "--name",
        SERVER,
        "--network",
        NETWORK,
        "--cap-add",
        "NET_ADMIN",
        IMAGE,
        "serve",
    )
    links = default_links()
    runs: list[dict[str, object]] = []
    try:
        if args.set in {"calibration", "all"}:
            for name, numbers in CALIBRATION_PROFILES.items():
                print(f"calibration: {name}", file=sys.stderr)
                for row in measure(made_up(name, numbers), CALIBRATION_CHANGES, args.reps):
                    runs.append({"set": "calibration", "link": numbers, **row})
        if args.set in {"exam", "all"}:
            for name in args.profiles or EXAM_PROFILES:
                p = links.profiles[name]
                print(f"exam: {name}", file=sys.stderr)
                numbers = {
                    f: getattr(p, f).value
                    for f in ("rtt_ms", "down_mbps", "up_mbps", "loss", "mtu")
                }
                for row in measure(p, EXAM_CHANGES, args.reps):
                    runs.append({"set": "exam", "link": numbers, **row})
    finally:
        docker("rm", "-f", SERVER, check=False)
    kernel = docker("run", "--rm", "--entrypoint", "uname", IMAGE, "-r").strip()
    report = {
        "what": (
            "Real TLS 1.3 connections (Go crypto/tls) through Linux netem; "
            "time until the first answer"
        ),
        "made": datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "host": f"{platform.system()} {platform.machine()}, container kernel {kernel}",
        "reps": args.reps,
        "minutes": round((time.monotonic() - started) / 60, 1),
        "runs": runs,
    }
    if args.output.exists() and args.set != "all":
        old = json.loads(args.output.read_text())
        keep = [r for r in old["runs"] if r["set"] != args.set]
        report["runs"] = keep + runs
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=1) + "\n")
    print(f"{len(runs)} runs in {report['minutes']} min -> {args.output}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
