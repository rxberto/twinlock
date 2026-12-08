"""Compare Twinlock with Zeek and Wireshark's tshark on the reference captures.

Usage: make compare      (needs Docker; writes docs/comparison/results.md)

The captures are Twinlock's test scenarios (tests/scenarios/data): made by
real stacks (Go's crypto/tls and x/crypto/ssh, quic-go) with the answer each
connection must get written next to it from how it was configured, never
from any of the tools compared. Half of them are the same conversations with
the server's packets, or the start of the connection, cut out: what a capture
taken at the wrong place looks like.

Zeek and tshark read handshakes; they do not give a post-quantum verdict. So
one rule, written below and the same for both, turns what they log into one:
the group the server chose is post-quantum (pq) or not (classical); a server
that answered with TLS 1.2 or older is classical; anything else is unknown.
The table counts where each tool's answer matches the expected one, and,
apart, the worst mistake: calling a connection post-quantum when it is not.
"""

import argparse
import json
import subprocess
import sys
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tests"))

from support.scenarios import cases  # noqa: E402

from twinlock import __version__  # noqa: E402
from twinlock.scan import scan  # noqa: E402

ZEEK = "zeek/zeek@sha256:3e411089767bdcb3c5e6c07c1326d8bbad95a7a5515c7fc345ca48373ca66366"
ZEEK_VERSION = "9.0.2"
TSHARK_IMAGE = "twinlock-compare-tshark"
TSHARK_VERSION = "4.4.19"
DATA = ROOT / "tests/scenarios/data"
OUT = ROOT / "docs/comparison/results.md"

# Post-quantum key exchanges by their IANA names and TLS codes. The same list
# for every tool: a lookup table, not a reading of the capture.
PQ_TLS = {"X25519MLKEM768", "SecP256r1MLKEM768", "SecP384r1MLKEM1024",
          "MLKEM512", "MLKEM768", "MLKEM1024", "X25519Kyber768Draft00"}  # fmt: skip
PQ_TLS_CODES = {4587, 4588, 4589, 512, 513, 514, 25497}
PQ_SSH = {"mlkem768x25519-sha256", "mlkem768nistp256-sha256", "mlkem1024nistp384-sha384",
          "sntrup761x25519-sha512", "sntrup761x25519-sha512@openssh.com"}  # fmt: skip

Key = tuple[str, str, int]  # client, server, server port


@dataclass
class Tally:
    right: int = 0
    false_pq: int = 0  # said pq when it is not: the worst mistake
    overclaim: int = 0  # gave pq or classical when the answer is not known
    missed: int = 0  # said unknown when the answer could be known


def tls_verdict(group: str | int | None, old_protocol: bool) -> str:
    if group not in (None, ""):
        name = str(group)
        code = (
            int(name.removeprefix("unknown-")) if name.removeprefix("unknown-").isdigit() else None
        )
        return "pq" if name in PQ_TLS or code in PQ_TLS_CODES else "classical"
    return "classical" if old_protocol else "unknown"


def zeek(captures: list[Path], work: Path) -> dict[str, dict[Key, list[str]]]:
    out: dict[str, dict[Key, list[str]]] = {}
    script = "; ".join(
        f"mkdir -p /out/{c.stem} && cd /out/{c.stem}"
        f" && zeek -C -r /in/{c.name} LogAscii::use_json=T"
        for c in captures
    )
    # Docker from the PATH, as `make compare` documents.
    subprocess.run(
        ["docker", "run", "--rm", "--network", "none", "-v", f"{DATA}:/in:ro", "-v",  # noqa: S607
         f"{work}:/out", ZEEK, "sh", "-c", script],
        check=True, capture_output=True,
    )  # fmt: skip
    for c in captures:
        found: dict[Key, list[tuple[float, str]]] = defaultdict(list)
        folder = work / c.stem
        for line in _lines(folder / "ssl.log"):
            key = (line["id.orig_h"], line["id.resp_h"], int(line["id.resp_p"]))
            old = line.get("version") in ("TLSv10", "TLSv11", "TLSv12", "SSLv3")
            found[key].append((line["ts"], tls_verdict(line.get("curve"), old)))
        for line in _lines(folder / "ssh.log"):
            key = (line["id.orig_h"], line["id.resp_h"], int(line["id.resp_p"]))
            kex = line.get("kex_alg")
            verdict = "unknown" if not kex else "pq" if kex in PQ_SSH else "classical"
            found[key].append((line["ts"], verdict))
        out[c.stem] = {k: [v for _, v in sorted(vs)] for k, vs in found.items()}
    return out


def _lines(path: Path) -> list[dict[str, Any]]:
    if not path.exists():
        return []
    return [json.loads(x) for x in path.read_text().splitlines() if x.startswith("{")]


def tshark(captures: list[Path]) -> dict[str, dict[Key, list[str]]]:
    """The last ServerHello (or TLS 1.2 ServerKeyExchange) of each stream."""
    out: dict[str, dict[Key, list[str]]] = {}
    fields = ["frame.time_epoch", "ip.src", "ipv6.src", "ip.dst", "ipv6.dst", "tcp.srcport",
              "udp.srcport", "tcp.stream", "udp.stream", "tls.handshake.type",
              "tls.handshake.extensions_key_share_group", "tls.handshake.server_named_curve",
              "tls.handshake.extensions.supported_version"]  # fmt: skip
    for c in captures:
        command = ["docker", "run", "--rm", "--network", "none", "-v", f"{DATA}:/in:ro",
                   TSHARK_IMAGE, "-n", "-r", f"/in/{c.name}", "-o",
                   "tcp.reassemble_out_of_order:TRUE", "-Y",
                   "tls.handshake.type == 2 || tls.handshake.type == 12", "-T", "fields",
                   "-E", "separator=|", "-E", "occurrence=a", "-E", "aggregator=,"]  # fmt: skip
        for f in fields:
            command += ["-e", f]
        done = subprocess.run(command, check=False, capture_output=True, text=True)
        if done.returncode not in (0, 2):  # 2: the file is cut short; what it read still counts
            raise RuntimeError(f"tshark failed on {c.name}: {done.stderr}")
        text = done.stdout
        streams: dict[tuple[str, str], dict[str, object]] = {}
        for row in text.splitlines():
            v = dict(zip(fields, row.split("|"), strict=True))
            stream = ("tcp" if v["tcp.stream"] else "udp", v["tcp.stream"] or v["udp.stream"])
            server, client = v["ip.src"] or v["ipv6.src"], v["ip.dst"] or v["ipv6.dst"]
            port = int((v["tcp.srcport"] or v["udp.srcport"]).split(",")[0])
            s = streams.setdefault(
                stream, {"key": (client, server, port), "ts": v["frame.time_epoch"]}
            )
            groups = [g for g in (v["tls.handshake.extensions_key_share_group"],
                                  v["tls.handshake.server_named_curve"]) if g]  # fmt: skip
            if groups:
                s["group"] = int(groups[-1].split(",")[-1], 0)
            if v["tls.handshake.extensions.supported_version"] == "":
                s["old"] = True  # a ServerHello without supported_versions: TLS 1.2 or older
            else:
                s["old"] = False
        found: dict[Key, list[tuple[float, str]]] = defaultdict(list)
        for s in streams.values():
            verdict = tls_verdict(s.get("group"), bool(s.get("old")))  # type: ignore[arg-type]
            found[s["key"]].append((float(s["ts"]), verdict))  # type: ignore[index,arg-type]
        out[c.stem] = {k: [v for _, v in sorted(vs)] for k, vs in found.items()}
    return out


def twinlock(captures: list[Path]) -> dict[str, dict[Key, list[str]]]:
    out: dict[str, dict[Key, list[str]]] = {}
    for c in captures:
        found: dict[Key, list[str]] = defaultdict(list)
        for r in scan(c).results:
            found[(r.client, r.server, r.port)].append(r.state)
        out[c.stem] = dict(found)
    return out


def score(expected: list[dict[str, object]], answers: dict[Key, list[str]]) -> Tally:
    t = Tally()
    queues = {k: list(v) for k, v in answers.items()}
    for conn in expected:
        key = (str(conn["client"]), str(conn["server"]), int(conn["port"]))  # type: ignore[call-overload]
        queue = queues.get(key, [])
        said = queue.pop(0) if queue else "unknown"  # a connection not logged is not known
        want = conn["state"]
        if said == want:
            t.right += 1
        elif said == "pq":
            t.false_pq += 1
        elif want == "unknown":
            t.overclaim += 1
        else:
            t.missed += 1
    return t


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--work", type=Path, default=ROOT / ".compare")
    args = parser.parse_args()
    chosen = [c for c in cases() if Path(c["path"]).parent == DATA]
    captures = [Path(c["path"]) for c in chosen]
    args.work.mkdir(exist_ok=True)
    subprocess.run(["docker", "build", "-q", "-t", TSHARK_IMAGE, "-f",  # noqa: S607
                    str(ROOT / "tools/compare/tshark.Dockerfile"), str(ROOT / "tools/compare")],
                   check=True, capture_output=True)  # fmt: skip
    tools = {
        f"Twinlock {__version__}": twinlock(captures),
        f"Zeek {ZEEK_VERSION}": zeek(captures, args.work),
        f"tshark {TSHARK_VERSION}": tshark(captures),
    }
    groups = {"complete": [c for c in chosen if not c["name"].startswith(("noanswer_", "nosyn_"))],
              "cut": [c for c in chosen
                      if c["name"].startswith(("noanswer_", "nosyn_"))]}  # fmt: skip
    total = {g: sum(len(c["connections"]) for c in cs) for g, cs in groups.items()}
    rows = []
    for name, answers in tools.items():
        tallies: dict[str, Tally] = {}
        for g, cs in groups.items():
            t = Tally()
            for c in cs:
                s = score(c["connections"], answers[Path(c["path"]).stem])
                t.right += s.right
                t.false_pq += s.false_pq
                t.overclaim += s.overclaim
                t.missed += s.missed
            tallies[g] = t
        rows.append((name, tallies))
    lines = [
        "# Results",
        "",
        "Written by `make compare` (scripts/compare.py). Do not edit by hand.",
        "",
        f"{len(chosen)} captures: {len(groups['complete'])} complete conversations "
        f"({total['complete']} connections) and {len(groups['cut'])} with the server's"
        f" packets or the start cut out ({total['cut']} connections).",
        "",
        "| Tool | Right, complete | Right, cut | Said post-quantum when it was not "
        "| Gave a verdict where none can be given | Said unknown when it could know |",
        "|---|---|---|---|---|---|",
    ]
    for name, per in rows:
        whole, cut = per["complete"], per["cut"]
        lines.append(
            f"| {name} | {whole.right} of {total['complete']} | {cut.right} of {total['cut']} "
            f"| {whole.false_pq + cut.false_pq} | {whole.overclaim + cut.overclaim} "
            f"| {whole.missed + cut.missed} |"
        )
    lines += ["", "Per capture (expected states, then each tool's):", "",
              "| Capture | Expected | " + " | ".join(n for n, _ in rows) + " |",
              "|---|---|" + "---|" * len(rows)]  # fmt: skip
    for c in chosen:
        stem = Path(c["path"]).stem
        expected = [str(x["state"]) for x in c["connections"]]
        said = []
        for _, answers in tools.items():
            queues = {k: list(v) for k, v in answers[stem].items()}
            got = []
            for x in c["connections"]:
                q = queues.get((str(x["client"]), str(x["server"]), int(x["port"])), [])
                got.append(q.pop(0) if q else "unknown")
            mark = "" if got == expected else " ✗"
            said.append(", ".join(got) + mark)
        lines.append(f"| `{c['name']}` | {', '.join(expected)} | " + " | ".join(said) + " |")
    OUT.parent.mkdir(exist_ok=True)
    OUT.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines[:12]))
    print(f"\nWritten to {OUT.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
