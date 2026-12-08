"""Show probe results as a table for people or as versioned JSON for programs.

Certificate names come from the server: they are escaped like everything
else that comes from the network.
"""

import json
import textwrap
from dataclasses import asdict

from twinlock import __version__
from twinlock.adapters.probe.run import MAX_WORKERS, Step
from twinlock.adapters.report import STATE_LABEL, safe
from twinlock.core.probe import CertificateInfo, ProbeResult
from twinlock.core.targets import Endpoint
from twinlock.core.verdict import CLASSICAL, PQ, UNKNOWN

SCHEMA = "https://github.com/rxberto/twinlock/blob/main/docs/schema/probe-v1.json"
SCHEMA_VERSION = 1
REASONS = {
    "ok": "server chose post-quantum",
    "server": "server chose a classical group",
    "mixed": "answers differ: some post-quantum, some not",
    "old_protocol": "TLS 1.2 or older only",
    "failed": "server refused the handshake",
    "no_answer": "no answer",
    "invalid": "server chose a group that was not offered",
    "unsupported": "unknown group",
}


def _yes(value: bool | None) -> str:
    return {True: "yes", False: "no", None: "?"}[value]


def table(results: list[ProbeResult]) -> str:
    lines = [f"{'KEY EXCH.':<10} {'CERT.':<10} {'SERVER':<27} GROUP", "-" * 79]
    for r in results:
        where = f"{r.host}:{r.port}" if ":" not in r.host else f"[{r.host}]:{r.port}"
        group = r.group or "-"
        kex, cert = STATE_LABEL[r.state], STATE_LABEL[r.certificate_state]
        lines.append(f"{kex:<10} {cert:<10} {safe(where)[:27]:<27} {safe(group)[:29]}")
        detail = REASONS[r.reason] + (f" ({safe(r.alert)})" if r.alert else "")
        lines.append(f"{'':<11}{detail}")
        lines.append(
            f"{'':<11}TLS 1.3 {_yes(r.tls13)}, TLS 1.2 {_yes(r.tls12)}, "
            f"post-quantum accepted {_yes(r.pq_supported)}"
        )
        if r.certificates:
            leaf = r.certificates[0]
            size = f" {leaf.key_size}" if leaf.key_size else ""
            expiry = "EXPIRED " if leaf.expired else "expires "
            lines.append(
                f"{'':<11}{safe(leaf.key_algorithm)}{size}, {safe(leaf.signature_algorithm)}, "
                f"{expiry}{leaf.not_after[:10]}"
            )
        lines += [f"{'':<11}{safe(e)[:68]}" for e in r.errors]
    return "\n".join(lines)


def dry_run(endpoints: list[Endpoint], steps: list[Step]) -> str:
    rounds = -(-len(endpoints) // MAX_WORKERS)  # endpoints go in parallel, MAX_WORKERS at a time
    seconds = rounds * len(steps)  # one connection per second per endpoint
    intro = (
        f"Dry run: nothing will be sent. Twinlock would contact {len(endpoints)} "
        f"endpoint(s), {len(steps)} connections each, at most one per second per endpoint "
        f"(about {seconds} s, {MAX_WORKERS} endpoints at a time)."
    )
    lines = [
        *textwrap.wrap(intro, 78),
        "",
        *(f"  {safe(e.host)}:{e.port}" + (f" (name {safe(e.sni)})" if e.sni else "")
          for e in endpoints),
        "",
        "For each one:",
        *(f"  {n}. {s.what}" for n, s in enumerate(steps, start=1)),
    ]  # fmt: skip
    return "\n".join(lines)


def to_json(results: list[ProbeResult]) -> str:
    doc = {
        "$schema": SCHEMA,
        "schema_version": SCHEMA_VERSION,
        "twinlock_version": __version__,
        "kind": "probe",
        "endpoints": [_result(r) for r in results],
    }
    return json.dumps(doc, indent=2, ensure_ascii=True)


def _result(r: ProbeResult) -> dict[str, object]:
    data = asdict(r)
    data["answers"] = [a.describe() for a in r.answers]
    data["pq_only"] = r.pq_only.describe() if r.pq_only else None
    return data


class ProbeFileError(ValueError):
    pass


_STATES = {PQ, CLASSICAL, UNKNOWN}


def _check(r: ProbeResult) -> None:
    """A probe file can be edited by hand: refuse values the rest of Twinlock cannot use."""
    if not 0 < r.port < 65536:
        raise ProbeFileError(f"{r.host}: port {r.port} out of range")
    if r.state not in _STATES or r.certificate_state not in _STATES:
        raise ProbeFileError(f"{r.host}: unknown state")
    if any(c.state not in _STATES for c in r.certificates):
        raise ProbeFileError(f"{r.host}: unknown certificate state")
    if r.reason not in REASONS:
        raise ProbeFileError(f"{r.host}: unknown reason {r.reason!r}")
    if r.address is not None and not isinstance(r.address, str):
        raise ProbeFileError(f"{r.host}: address must be text")


def from_json(text: str) -> list[ProbeResult]:
    """Read back what `twinlock probe --json` wrote, for reports and CBOMs."""
    try:
        doc = json.loads(text)
        if doc.get("kind") != "probe" or doc.get("schema_version") != SCHEMA_VERSION:
            raise ProbeFileError("not a probe file from this version of Twinlock")
        out = []
        for e in doc["endpoints"]:
            r = ProbeResult(host=str(e["host"]), port=int(e["port"]), sni=e["sni"])
            for name in ("address", "tls13", "tls12", "state", "reason", "group", "group_code",
                         "alert", "pq_supported", "certificate_state", "errors"):  # fmt: skip
                setattr(r, name, e[name])
            r.certificates = [CertificateInfo(**c) for c in e["certificates"]]
            _check(r)
            out.append(r)
        return out
    except (KeyError, TypeError, ValueError, AttributeError) as err:
        if isinstance(err, ProbeFileError):
            raise
        raise ProbeFileError(f"not a valid probe file: {err}") from err
