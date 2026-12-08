"""`twinlock satellite` and `twinlock quantum`."""

import argparse
import json
import sys
from datetime import UTC, date, datetime
from pathlib import Path

from twinlock.adapters.report import safe

RESULT_WORDS = {
    "works": "works", "partial": "PARTIAL", "breaks": "BREAKS", "no_link": "no link",
    "unknown": "not known",
}  # fmt: skip


def _day(text: str) -> date:
    try:
        day = date.fromisoformat(text)
    except ValueError:
        raise argparse.ArgumentTypeError("use a date like 2026-12-08") from None
    if not 2000 <= day.year <= 2100:
        raise argparse.ArgumentTypeError("the day must be between 2000 and 2100")
    return day


def add_parsers(commands: "argparse._SubParsersAction[argparse.ArgumentParser]") -> None:
    from twinlock.core.simulate import PRESETS

    s = commands.add_parser(
        "satellite",
        help="hour by hour, when a change works on a satellite link (offline, stored orbits)",
        description=(
            "For every network of the alias file that says where it is (latitude, longitude) "
            "and which satellites it uses (orbits or geo_longitude), works out the satellites in "
            "view, hour by hour, and whether a connection gets through today and after the "
            "change, with the cheapest remedy. Uses stored orbital elements: nothing is "
            "downloaded."
        ),
    )
    s.add_argument("--aliases", type=Path, required=True, help="alias file with networks")
    s.add_argument("--change", choices=sorted(PRESETS), default="hybrid",
                   help="what to change (default hybrid)")  # fmt: skip
    s.add_argument("--client-cert", action="store_true", help="clients also send a certificate")
    s.add_argument("--day", type=_day, help="day to look at, 2000 to 2100 (default today)")
    s.add_argument("--elements", type=Path,
                   help="your own orbital elements (two- or three-line sets)")  # fmt: skip
    s.add_argument("--links", type=Path, help="link profiles file (see examples/links.toml)")
    s.add_argument("--json", action="store_true", help="print JSON")

    q = commands.add_parser(
        "quantum",
        help="quantum risk by kind of data (Mosca) and quantum key distribution links",
        description=(
            "Two separate things. `risk`: for each kind of data, is it still secret when a "
            "quantum computer could read it? Compares your years with published scenarios; "
            "Twinlock predicts no date. `qkd`: how much key each link of a quantum key "
            "distribution network makes. `keyserver`: a simulated key server with the ETSI GS "
            "QKD 014 interface, on this machine only, for trying applications."
        ),
    )
    sub = q.add_subparsers(dest="quantum_command", metavar="{risk,qkd,keyserver}")
    r = sub.add_parser("risk", help="Mosca's inequality for each kind of data")
    r.add_argument("--file", type=Path, default=Path("examples/quantum.toml"))
    r.add_argument("--json", action="store_true", help="print JSON")
    k = sub.add_parser("qkd", help="key rate of each link of a QKD network")
    k.add_argument("--file", type=Path, default=Path("examples/qkd-metro.toml"))
    k.add_argument("--json", action="store_true", help="print JSON")
    ks = sub.add_parser("keyserver", help="simulated ETSI GS QKD 014 key server (127.0.0.1)")
    ks.add_argument("--port", type=int, default=8014, help="port on 127.0.0.1 (default 8014)")


def run(args: argparse.Namespace) -> int:
    from twinlock.core.links import LinksError
    from twinlock.core.orbits import OrbitsError
    from twinlock.core.quantum import QuantumError
    from twinlock.core.twin import AliasError

    try:
        if args.command == "satellite":
            return _satellite(args)
        if args.quantum_command == "risk":
            return _risk(args)
        if args.quantum_command == "qkd":
            return _qkd(args)
        if args.quantum_command == "keyserver":
            return _keyserver(args)
        print("twinlock quantum: choose risk, qkd or keyserver", file=sys.stderr)
        return 2
    except (AliasError, LinksError, OrbitsError, QuantumError) as err:
        print(f"twinlock: {err}", file=sys.stderr)
        return 2
    except OSError as err:
        print(f"twinlock: {err}", file=sys.stderr)
        return 1


def _satellite(args: argparse.Namespace) -> int:
    from twinlock.adapters.satellite_report import report
    from twinlock.core.simulate import PRESETS, Change
    from twinlock.simulate_cli import _links
    from twinlock.twin_cli import _aliases

    preset = PRESETS[args.change]
    change = Change(preset.kem, preset.signature, preset.chain, args.client_cert)
    day = args.day or datetime.now(UTC).date()
    found = report(_aliases(args), _links(args.links), change, day, args.elements)
    if args.json:
        print(json.dumps(found, indent=1))
        return 0
    if not found:
        print("No network in the alias file says where it is and which satellites it uses.")
        print("Add latitude, longitude and orbits (or geo_longitude) to a [[network]].")
        return 0
    print(f"Change: {change.name}   Day: {day.isoformat()}")
    for r in found:
        print("")
        print(f"{safe(str(r['network']))} ({r['cidr']})")
        geo = r.get("geo")
        if isinstance(geo, dict) and not geo["visible"]:
            print(f"  Geostationary at {geo['orbital_slot_deg']:g}°: below the horizon from "
                  "here, so there is no link")  # fmt: skip
        elif isinstance(geo, dict):
            rtt = geo["round_trip_ms"]["value"]
            print(f"  Geostationary at {geo['orbital_slot_deg']:g}°: {geo['range_km']:,.0f} km, "
                  f"{geo['elevation_deg']:.0f}° above the horizon; distance alone: {rtt:.0f} ms "
                  "round trip (modelled)")  # fmt: skip
        low = r.get("low_orbit")
        if not isinstance(low, dict):
            continue
        el = low["elements"]
        warn = "  OLD: refresh them" if el["stale"] else ""
        print(f"  {low['constellation']}: {low['satellites']} satellites, elements of "
              f"{el['epoch']} ({el['age_days']:g} days){warn}")  # fmt: skip
        print(
            f"  Local time ({r['timezone']}); the machine waits {low['timeout_s']['value']:g} s "
            f"({low['timeout_s']['origin']}); link: {low['profile']}"
        )
        print(f"  {'HOUR':<6}{'TODAY':>6}{'AFTER':>7}  RESULT    WHY")
        for h in low["hours"]:
            print(f"  {h['hour']:02d}:00 {h['today']:>5.0%} {h['after']:>6.0%}  "
                  f"{RESULT_WORDS[h['result']]:<9} {h['why']}")  # fmt: skip
        if low["recommended"]:
            print(f"  Cheapest remedy that helps: {low['recommended'].replace('_', ' ')}")
        elif low["remedy_needed"]:
            print("  No remedy on the list makes it work: a smaller change is needed.")
        print("  Shares are minutes of the hour when a new connection gets through (modelled).")
    return 0


def _risk(args: argparse.Namespace) -> int:
    from dataclasses import asdict

    from twinlock.core.quantum import parse_risk

    plan = parse_risk(args.file.read_text(encoding="utf-8"))
    if args.json:
        print(json.dumps({"year": plan.year, "scenarios": [asdict(s) for s in plan.scenarios],
                          "risks": [asdict(r) for r in plan.risks]}, indent=1))  # fmt: skip
        return 0
    print("Mosca: data is at risk when secrecy years + migration years > years to a quantum")
    print("computer. Twinlock predicts no date; the scenarios are published views:")
    for s in plan.scenarios:
        print(f"  {s.name}: {s.years.value:g} years. {safe(s.source)}")
    print("")
    names = [s.name for s in plan.scenarios]
    print(f"{'DATA':<36}{'SECRET':>7}{'MIGRATE':>8}  " + "  ".join(f"{n:>14}" for n in names))
    rows: dict[str, list[str]] = {}
    for r in plan.risks:
        rows.setdefault(r.data, [f"{r.shelf_years:>7g}", f"{r.migration_years:>8g}"])
        rows[r.data].append(
            f"{('AT RISK +' + format(r.years_exposed, 'g')) if r.at_risk else 'ok':>14}"
        )
    for data, cells in rows.items():
        print(f"{safe(data)[:35]:<36}{cells[0]}{cells[1]}  " + "  ".join(cells[2:]))
    print("\nYears exposed: how long the data stays readable after the scenario's date.")
    return 0


def _qkd(args: argparse.Namespace) -> int:
    from twinlock.core.quantum import max_distance_km, parse_network

    system, links = parse_network(args.file.read_text(encoding="utf-8"))
    if args.json:
        print(json.dumps({
            "system": system.name,
            "max_distance_km": round(max_distance_km(system), 1),
            "links": [
                {"a": x.a, "b": x.b, "kind": x.kind, "km": x.km, "note": x.note,
                 "bits_per_second": {"value": x.bits_per_second.value,
                                     "origin": x.bits_per_second.origin,
                                     "source": x.bits_per_second.source}}
                for x in links
            ],
        }, indent=1))  # fmt: skip
        return 0
    print(f"Fibre system: {system.name}; no key beyond {max_distance_km(system):.0f} km.")
    print("Key rates are modelled (decoy BB84, Ma et al. 2005) or measured (Micius, 2017).\n")
    print(f"{'LINK':<32}{'KIND':<10}{'KM':>6}  {'KEY':>12}  NOTE")
    for x in links:
        rate = x.bits_per_second.value
        shown = f"{rate / 1000:,.2f} kbit/s" if rate >= 1000 else f"{rate:,.1f} bit/s"
        km = f"{x.km:g}" if x.kind == "fibre" else "-"
        print(f"{safe(x.a + ' - ' + x.b)[:31]:<32}{x.kind:<10}{km:>6}  {shown:>12}  {x.note}")
    print("\nQKD makes keys, it does not authenticate: each link still needs classical or")
    print("post-quantum authentication. See docs/quantum.md.")
    return 0


def _keyserver(args: argparse.Namespace) -> int:
    try:
        import uvicorn

        from twinlock.adapters.keyserver_api import create_app
    except ImportError:
        print("twinlock: the key server needs FastAPI and Uvicorn, which come with Twinlock: "
              "reinstall it", file=sys.stderr)  # fmt: skip
        return 1
    if not 1024 <= args.port <= 65535:
        print("twinlock: --port must be from 1024 to 65535", file=sys.stderr)
        return 2
    print(f"Simulated ETSI GS QKD 014 key server on http://127.0.0.1:{args.port}")
    print("Two key servers, KME_A (application SAE_A) and KME_B (SAE_B), sharing random keys.")
    print("  GET  /KME_A/api/v1/keys/SAE_B/status")
    print('  POST /KME_A/api/v1/keys/SAE_B/enc_keys    {"number": 1, "size": 256}')
    print('  POST /KME_B/api/v1/keys/SAE_A/dec_keys    {"key_IDs": [{"key_ID": "..."}]}')
    print("NOT a quantum device and NOT secure: keys live in memory, for trying applications.")
    uvicorn.run(create_app(), host="127.0.0.1", port=args.port, log_level="warning")
    return 0
