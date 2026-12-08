"""Show a scan as a table for people or as versioned JSON for programs.

Names come from the network (SNI is written by whoever sends the
ClientHello), so every one of them is escaped before it reaches a terminal.
"""

import json
import textwrap
from collections import Counter
from dataclasses import asdict

from twinlock import __version__
from twinlock.core.verdict import Result, Scan

SCHEMA = "https://github.com/rxberto/twinlock/blob/main/docs/schema/scan-v1.json"
SCHEMA_VERSION = 1
WIDTH = 79  # fits an 80-column terminal without wrapping

REASONS = {
    "ok": "server chose post-quantum",
    "server": "server refused post-quantum",
    "client": "client did not ask for it",
    "old_protocol": "protocol too old for post-quantum",
    "partial": "start of connection missing",
    "no_answer": "no server answer seen",
    "resumed": "resumed, no new exchange",
    "unsupported": "unknown method",
    "failed": "handshake failed",
    "invalid": "server chose a group the client never offered",
}
HINTS = {
    "pq_only": "the client offered only post-quantum groups",
    "large_hello": "the offer needed {packets} packets ({size} bytes, measured) "
    "and was never acknowledged; "
    "some older equipment drops what does not fit in one",
}
STATE_LABEL = {"pq": "PQ", "classical": "CLASSICAL", "unknown": "UNKNOWN"}


def safe(text: str) -> str:
    """Printable ASCII only: control and non-ASCII characters become escapes."""
    out = []
    for ch in text:
        code = ord(ch)
        if 0x20 <= code < 0x7F and ch != "\\":
            out.append(ch)
        elif ch == "\\":
            out.append("\\\\")
        elif code < 0x100:
            out.append(f"\\x{code:02x}")
        else:
            out.append(f"\\u{code:04x}" if code < 0x10000 else f"\\U{code:08x}")
    return "".join(out)


def _cut(text: str, width: int) -> str:
    return text if len(text) <= width else text[: width - 1] + "~"


def summary(scan: Scan) -> str:
    counts = Counter(r.state for r in scan.results)
    total = len(scan.results)
    if total == 0:
        return "No TLS, SSH or QUIC handshakes found in this capture."
    noun = "connection" if total == 1 else "connections"
    sentence = (
        f"{total} {noun}: {counts['pq']} post-quantum, {counts['classical']} classical, "
        f"{counts['unknown']} unknown."
    )
    blockers = Counter(r.reason for r in scan.results if r.state == "classical")
    if blockers:
        reason, n = blockers.most_common(1)[0]
        who = {
            "server": "servers that refuse it",
            "client": "clients that do not offer it",
            "old_protocol": "protocol too old for post-quantum",
            "partial": "connections seen only in part",
        }[reason]
        sentence += f" Most classical ones are held back by {who} ({n})."
    failed = sum(1 for r in scan.results if r.reason == "failed")
    if failed:
        sentence += f" {failed} could not connect at all."
    return sentence


def table(scan: Scan) -> str:
    header = f"{'STATE':<9} {'SERVER':<21} {'NAME':<20} KEY EXCHANGE"
    lines = [header, "-" * 79]
    for r in scan.results:
        server = f"{r.server}:{r.port}" if ":" not in r.server else f"[{r.server}]:{r.port}"
        name = safe(r.sni) if r.sni else "-"
        if r.ech:
            name = "(ECH) " + name
        group = safe(r.group) if r.group else "-"
        if r.draft:
            group += " (draft)"
        state = STATE_LABEL[r.state]
        lines.append(f"{state:<9} {_cut(server, 21):<21} {_cut(name, 20):<20} {_cut(group, 26)}")
        detail = f"{safe(r.version) if r.version else r.protocol.upper()}, {REASONS[r.reason]}"
        if r.alert:
            detail += f": server sent {safe(r.alert)}"
        if r.resumed:
            detail += ", resumed session"
        lines.append(f"{'':<10}{_cut(detail, 69)}")
        if r.hint:
            hint = HINTS[r.hint].format(packets=r.hello_packets, size=r.hello_size)
            lines += [f"{'':<10}{part}" for part in textwrap.wrap("likely: " + hint, 69)]
    lines.append("")
    lines.append(summary(scan))
    if scan.truncated:
        lines.append("The capture file is cut short: the last packets could not be read.")
    if scan.other_flows:
        lines.append(f"{scan.other_flows} other flows were not TLS, SSH or QUIC and were skipped.")
    return "\n".join(_wrap(line) for line in lines)


def _wrap(line: str) -> str:
    if len(line) <= WIDTH:
        return line
    words, out, current = line.split(" "), [], ""
    for w in words:
        if current and len(current) + 1 + len(w) > WIDTH:
            out.append(current)
            current = w
        else:
            current = f"{current} {w}" if current else w
    out.append(current)
    return "\n".join(out)


def _result_json(r: Result) -> dict[str, object]:
    data = asdict(r)
    data.pop("first_seen")
    return data


def to_json(scan: Scan) -> str:
    counts = Counter(r.state for r in scan.results)
    doc = {
        "$schema": SCHEMA,
        "schema_version": SCHEMA_VERSION,
        "twinlock_version": __version__,
        "capture": scan.capture,
        "frames": scan.frames,
        "truncated": scan.truncated,
        "other_flows": scan.other_flows,
        "summary": {
            "connections": len(scan.results),
            "pq": counts["pq"],
            "classical": counts["classical"],
            "unknown": counts["unknown"],
        },
        "connections": [_result_json(r) for r in scan.results],
    }
    return json.dumps(doc, indent=2, ensure_ascii=True)
