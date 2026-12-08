"""Show probe results as a table for people or as versioned JSON for programs.

Certificate names come from the server: they are escaped like everything
else that comes from the network.
"""

import json
import textwrap
from collections import Counter
from dataclasses import asdict
from datetime import UTC, datetime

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
    "unstable": "post-quantum when it answered, but some answers were missing",
    "not_tls": "server answered, but not with TLS",
    "invalid": "answer makes no sense (a group not offered, or a broken message)",
    "unsupported": "unknown group",
    "unresolved": "the name did not resolve: nothing was sent",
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
    per_host = Counter(e.host for e in endpoints)  # ports of one host share its brake
    seconds = max(rounds, max(per_host.values(), default=0)) * len(steps)
    intro = (
        f"Dry run: nothing will be sent. Twinlock would contact {len(endpoints)} "
        f"endpoint(s), {len(steps)} connections each, at most one per second per host "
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


def to_json(results: list[ProbeResult], now: datetime | None = None) -> str:
    doc = {
        "$schema": SCHEMA,
        "schema_version": SCHEMA_VERSION,
        "twinlock_version": __version__,
        "kind": "probe",
        "generated": (now or datetime.now(UTC)).astimezone(UTC).isoformat(timespec="seconds"),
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
_LISTS = {"answers", "pq_only", "certificates", "errors"}  # read apart, or only shown
_TEXT, _NUMBER, _FLAG = (str,), (int,), (bool,)
_FIELDS: dict[str, tuple[tuple[type, ...], bool]] = {  # name: (types, may be null)
    "host": (_TEXT, False), "port": (_NUMBER, False), "sni": (_TEXT, True),
    "address": (_TEXT, True), "tls13": (_FLAG, True), "tls12": (_FLAG, True),
    "state": (_TEXT, False), "reason": (_TEXT, False), "group": (_TEXT, True),
    "group_code": (_NUMBER, True), "alert": (_TEXT, True), "pq_supported": (_FLAG, True),
    "certificate_state": (_TEXT, False), "chain_complete": (_FLAG, True),
}  # fmt: skip
_CERTIFICATE: dict[str, tuple[tuple[type, ...], bool]] = {
    "subject": (_TEXT, False), "issuer": (_TEXT, False), "signature_algorithm": (_TEXT, False),
    "key_algorithm": (_TEXT, False), "key_size": (_NUMBER, True), "not_after": (_TEXT, False),
    "expired": (_FLAG, False), "state": (_TEXT, False),
}  # fmt: skip


def _typed(where: str, data: dict[str, object], spec: dict[str, tuple[tuple[type, ...], bool]]
           ) -> dict[str, object]:  # fmt: skip
    if not isinstance(data, dict):
        raise ProbeFileError(f"{where}: expected an object")
    extra = set(data) - set(spec) - _LISTS
    if extra:  # nothing but metadata may ride along (no keys, no bodies)
        raise ProbeFileError(f"{where}: unexpected field {sorted(extra)[0]!r}")
    out = {}
    for name, (types, nullable) in spec.items():
        value = data[name]
        ok = (value is None and nullable) or (
            isinstance(value, types) and not (types != _FLAG and isinstance(value, bool))
        )
        if not ok:
            raise ProbeFileError(f"{where}: {name} has the wrong type")
        out[name] = value
    return out


def _check(r: ProbeResult) -> None:
    """A probe file can be edited by hand: refuse values the rest of Twinlock cannot use."""
    if not 0 < r.port < 65536:
        raise ProbeFileError(f"{r.host}: port {r.port} out of range")
    if r.group_code is not None and not 0 <= r.group_code < 65536:
        raise ProbeFileError(f"{r.host}: group_code out of range")
    if r.state not in _STATES or r.certificate_state not in _STATES:
        raise ProbeFileError(f"{r.host}: unknown state")
    if any(c.state not in _STATES for c in r.certificates):
        raise ProbeFileError(f"{r.host}: unknown certificate state")
    if r.reason not in REASONS:
        raise ProbeFileError(f"{r.host}: unknown reason {r.reason!r}")
    for c in r.certificates:
        try:
            datetime.fromisoformat(c.not_after)
        except ValueError:
            raise ProbeFileError(f"{r.host}: not_after is not a date") from None
        if c.key_size is not None and not 0 < c.key_size <= 65536:
            raise ProbeFileError(f"{r.host}: key_size out of range")


def probe_time(text: str) -> datetime | None:
    """When the probe file was written (files from 0.3.0 do not say)."""
    try:
        value = json.loads(text).get("generated")
        when = datetime.fromisoformat(value) if isinstance(value, str) else None
    except (ValueError, AttributeError):
        return None
    return when if when is not None and when.tzinfo is not None else None


def from_json(text: str) -> list[ProbeResult]:
    """Read back what `twinlock probe --json` wrote, for reports and CBOMs.

    Every field is checked: a file edited by hand cannot make the report lie
    (a "no" read as true) or crash it.
    """
    try:
        doc = json.loads(text)
        if doc.get("kind") != "probe" or doc.get("schema_version") != SCHEMA_VERSION:
            raise ProbeFileError("not a probe file from this version of Twinlock")
        out = []
        for n, e in enumerate(doc["endpoints"]):
            fields = _typed(f"endpoint {n + 1}", e, _FIELDS)
            r = ProbeResult(**fields)  # type: ignore[arg-type]
            errors = e["errors"]
            if not isinstance(errors, list) or not all(isinstance(x, str) for x in errors):
                raise ProbeFileError(f"endpoint {n + 1}: errors must be a list of text")
            r.errors = errors
            if not isinstance(e["certificates"], list):
                raise ProbeFileError(f"endpoint {n + 1}: certificates must be a list")
            r.certificates = [
                CertificateInfo(**_typed(f"endpoint {n + 1}", c, _CERTIFICATE))  # type: ignore[arg-type]
                for c in e["certificates"]
            ]
            _check(r)
            out.append(r)
        return out
    except (KeyError, TypeError, ValueError, AttributeError) as err:
        if isinstance(err, ProbeFileError):
            raise
        raise ProbeFileError(f"not a valid probe file: {err}") from err
