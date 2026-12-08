"""The twin on disk: one SQLite file, created and upgraded by numbered migrations.

Sightings go in; machines, services and links are worked out from them by the
rules in twinlock.core.twin. Each sighting is stored once (a digest of its
content is unique), so importing the same thing twice changes nothing.
"""

import hashlib
import json
import os
import sqlite3
from collections.abc import Iterable
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from pathlib import Path

from twinlock.adapters.store.migrations import MIGRATIONS
from twinlock.core.inventory import Asset, Inventory
from twinlock.core.priority import Facts
from twinlock.core.probe import CertificateInfo, ProbeResult
from twinlock.core.twin import (
    Aliases,
    ServiceView,
    Sighting,
    Snapshot,
    combine,
    identify,
    profile_for,
)

_TWIN_TABLES = {"machines", "addresses", "names", "services", "links", "observations"}
TIME = "%Y-%m-%dT%H:%M:%S.%fZ"  # one fixed format, so text order is time order


class TwinError(ValueError):
    pass


def stamp(at: datetime) -> str:
    if at.tzinfo is None:
        raise TwinError("times must carry a time zone")
    return at.astimezone(UTC).strftime(TIME)


def unstamp(text: str) -> datetime:
    # fromisoformat reads TIME (with its Z) about 40 times faster than strptime.
    when = datetime.fromisoformat(text)
    if when.utcoffset() is None:
        raise TwinError(f"a stored time has no time zone: {text!r}")
    return when.astimezone(UTC)


@dataclass(slots=True)
class ImportStats:
    sightings: int = 0
    new: int = 0  # observations not seen before
    warnings: list[str] = field(default_factory=list)


@dataclass(frozen=True, slots=True)
class MachineRow:
    key: str
    label: str
    kind: str | None
    addresses: tuple[str, ...]
    names: tuple[str, ...]
    first_seen: datetime | None
    last_seen: datetime | None
    active: bool


@dataclass(frozen=True, slots=True)
class Dependent:
    machine: str
    depth: int  # 1: connects to it directly
    via: str  # the service it uses


@dataclass(slots=True)
class _Live:
    """A service on one day: everything seen of it inside the window."""

    view_key: tuple[str, int, str, str]
    states: set[str] = field(default_factory=set)
    reasons: set[str] = field(default_factory=set)
    groups: set[str] = field(default_factory=set)
    versions: set[str] = field(default_factory=set)
    clients: dict[int, str] = field(default_factory=dict)  # client machine -> link profile
    profiles: set[str] = field(default_factory=set)


class Twin:
    def __init__(self, path: Path | str, aliases: Aliases | None = None) -> None:
        self.path = Path(path)
        self.aliases = aliases or Aliases()
        new = not self.path.exists()
        if new:  # a twin describes a network: readable by its owner only
            fd = os.open(self.path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
            os.close(fd)
        self.db = sqlite3.connect(self.path)
        # A twin file may come from someone else: whatever its schema holds
        # (triggers, views) must not run functions with side effects, and SQL
        # must not be able to corrupt the file on purpose.
        self.db.setconfig(sqlite3.SQLITE_DBCONFIG_DEFENSIVE, True)
        self.db.setconfig(sqlite3.SQLITE_DBCONFIG_TRUSTED_SCHEMA, False)
        self.db.execute("PRAGMA foreign_keys = ON")
        try:
            self.version = self._migrate()
        except sqlite3.DatabaseError as err:
            self.db.close()
            raise TwinError(f"{self.path} is not a Twinlock twin: {err}") from err
        except BaseException:
            self.db.close()
            raise

    def close(self) -> None:
        self.db.close()

    def __enter__(self) -> "Twin":
        return self

    def __exit__(self, *exc: object) -> None:
        self.close()

    # ------------------------------------------------------------ schema

    def _migrate(self) -> int:
        (version,) = self.db.execute("PRAGMA user_version").fetchone()
        if version > len(MIGRATIONS):
            raise TwinError(
                f"{self.path} was made by a newer Twinlock (schema {version}); update Twinlock"
            )
        tables = {name for (name,) in self.db.execute(
            "SELECT name FROM sqlite_master WHERE type = 'table'")}  # fmt: skip
        if (version == 0 and tables) or (version > 0 and not tables >= _TWIN_TABLES):
            raise TwinError(f"{self.path} is an SQLite file, but not a Twinlock twin")
        for number in range(version + 1, len(MIGRATIONS) + 1):
            with self.db:  # each migration is all or nothing
                self.db.executescript(
                    f"BEGIN; {MIGRATIONS[number - 1]} PRAGMA user_version = {number}; COMMIT;"
                )
        return len(MIGRATIONS)

    # ------------------------------------------------------------ import

    def add(self, sightings: Iterable[Sighting]) -> ImportStats:
        stats = ImportStats()
        warnings: set[str] = set()
        with self.db:
            for s in sightings:
                stats.sightings += 1
                digest = _digest(s)
                known = "SELECT 1 FROM observations WHERE digest = ?"
                if self.db.execute(known, (digest,)).fetchone():
                    continue  # already in the twin: touch nothing
                server_id, warning = self._machine(s.server, s.names, probed=s.client is None)
                if warning:
                    warnings.add(warning)
                service_id = self._service(server_id, s)
                link_id = None
                if s.client is not None:
                    client_id, warning = self._machine(s.client, (), probed=False)
                    if warning:
                        warnings.add(warning)
                    link_id = self._link(
                        client_id, service_id, profile_for(self.aliases, s.client, s.server)
                    )
                cur = self.db.execute(
                    "INSERT OR IGNORE INTO observations (digest, at, source, service_id, link_id,"
                    " state, reason, grp, version) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                    (
                        digest,
                        stamp(s.at),
                        s.source,
                        service_id,
                        link_id,
                        s.state,
                        s.reason,
                        s.group,
                        s.version,
                    ),
                )
                stats.new += cur.rowcount
                if s.certificate is not None:
                    c = s.certificate
                    self.db.execute(
                        "INSERT OR IGNORE INTO certificates (digest, at, source, service_id,"
                        " subject, signature_algorithm, key_algorithm, key_size, not_after, state)"
                        " VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                        (
                            digest + ":certificate",
                            stamp(s.at),
                            s.source,
                            service_id,
                            c.subject,
                            c.signature_algorithm,
                            c.key_algorithm,
                            c.key_size,
                            c.not_after,
                            c.state,
                        ),
                    )
        stats.warnings = sorted(warnings)
        return stats

    def _machine(
        self, address: str, names: tuple[str, ...], *, probed: bool
    ) -> tuple[int, str | None]:
        """The machine behind an address and the names seen on it.

        Names from a capture are what a client asked for (SNI): anyone can send
        any. They label a machine but never merge two; only a probe, which
        resolved the name itself, can.
        """
        identity = identify(self.aliases, address, names, probed=probed)
        key = identity.key
        if key.startswith("name:"):
            # A name-only sighting (a probe that did not resolve, or a shared
            # address): if a probe found that name on one machine, it is that one.
            # Names clients sent (SNI) do not count: anyone can send any.
            rows = self.db.execute(
                "SELECT DISTINCT machine_id FROM names WHERE name = ? AND probed = 1",
                (key[5:],),
            ).fetchall()
            if len(rows) == 1:
                return rows[0][0], identity.warning
        row = self.db.execute("SELECT id FROM machines WHERE key = ?", (key,)).fetchone()
        if row is None:
            cur = self.db.execute(
                "INSERT INTO machines (key, label, kind) VALUES (?, ?, ?)",
                (key, identity.label, identity.kind),
            )
            machine_id = int(cur.lastrowid or 0)
        else:
            machine_id = row[0]
            if identity.kind:
                self.db.execute(
                    "UPDATE machines SET kind = ? WHERE id = ?", (identity.kind, machine_id)
                )
        if key.startswith(("ip:", "alias:")) and address not in self.aliases.shared:
            # a shared address belongs to no one machine
            self.db.execute(
                "INSERT OR IGNORE INTO addresses (address, machine_id) VALUES (?, ?)",
                (address, machine_id),
            )
        mine = key[6:] if key.startswith("alias:") else None
        for name in names:
            owner = self.aliases.owner_of(name)
            if owner is not None and owner.name != mine:
                continue  # the alias file gives this name to another machine
            self.db.execute(
                "INSERT OR IGNORE INTO names (name, machine_id) VALUES (?, ?)", (name, machine_id)
            )
            if probed:
                self.db.execute(
                    "UPDATE names SET probed = 1 WHERE name = ? AND machine_id = ?",
                    (name, machine_id),
                )
                if key.startswith(("ip:", "alias:")):
                    self._absorb(f"name:{name}", machine_id)
        if key.startswith("ip:") and names:
            # Prefer a name a probe confirmed over one a client asked for.
            best = self.db.execute(
                "SELECT name FROM names WHERE machine_id = ? ORDER BY probed DESC, name LIMIT 1",
                (machine_id,),
            ).fetchone()
            label = best[0] if best else address  # its only name belongs to another machine
            self.db.execute("UPDATE machines SET label = ? WHERE id = ?", (label, machine_id))
        return machine_id, identity.warning

    def _absorb(self, key: str, into: int) -> None:
        """A machine known only by a name turns out to have an address: one machine."""
        row = self.db.execute("SELECT id FROM machines WHERE key = ?", (key,)).fetchone()
        if row is None or row[0] == into:
            return
        old = row[0]
        for service_id, port, transport, protocol in self.db.execute(
            "SELECT id, port, transport, protocol FROM services WHERE machine_id = ?", (old,)
        ).fetchall():
            target = self.db.execute(
                "SELECT id FROM services WHERE machine_id = ? AND port = ? AND transport = ?"
                " AND protocol = ?",
                (into, port, transport, protocol),
            ).fetchone()
            if target is None:
                self.db.execute(
                    "UPDATE services SET machine_id = ? WHERE id = ?", (into, service_id)
                )
                continue
            for table in ("observations", "certificates"):
                self.db.execute(
                    f"UPDATE {table} SET service_id = ? WHERE service_id = ?",  # noqa: S608
                    (target[0], service_id),
                )
            for link_id, client_id in self.db.execute(
                "SELECT id, client_id FROM links WHERE service_id = ?", (service_id,)
            ).fetchall():
                existing = self.db.execute(
                    "SELECT id FROM links WHERE client_id = ? AND service_id = ?",
                    (client_id, target[0]),
                ).fetchone()
                if existing is None:
                    self.db.execute(
                        "UPDATE links SET service_id = ? WHERE id = ?", (target[0], link_id)
                    )
                else:
                    self.db.execute(
                        "UPDATE observations SET link_id = ? WHERE link_id = ?",
                        (existing[0], link_id),
                    )
                    self.db.execute("DELETE FROM links WHERE id = ?", (link_id,))
            self.db.execute("DELETE FROM services WHERE id = ?", (service_id,))
        self.db.execute("UPDATE links SET client_id = ? WHERE client_id = ?", (into, old))
        self.db.execute(
            "INSERT OR IGNORE INTO names (name, machine_id, probed)"
            " SELECT name, ?, probed FROM names WHERE machine_id = ?",
            (into, old),
        )
        self.db.execute("DELETE FROM names WHERE machine_id = ?", (old,))
        self.db.execute("UPDATE addresses SET machine_id = ? WHERE machine_id = ?", (into, old))
        self.db.execute("DELETE FROM machines WHERE id = ?", (old,))

    def _service(self, machine_id: int, s: Sighting) -> int:
        self.db.execute(
            "INSERT OR IGNORE INTO services (machine_id, port, transport, protocol)"
            " VALUES (?, ?, ?, ?)",
            (machine_id, s.port, s.transport, s.protocol),
        )
        (service_id,) = self.db.execute(
            "SELECT id FROM services WHERE machine_id = ? AND port = ? AND transport = ?"
            " AND protocol = ?",
            (machine_id, s.port, s.transport, s.protocol),
        ).fetchone()
        return int(service_id)

    def _link(self, client_id: int, service_id: int, profile: str) -> int:
        self.db.execute(
            "INSERT OR IGNORE INTO links (client_id, service_id, profile) VALUES (?, ?, ?)",
            (client_id, service_id, profile),
        )
        (link_id, current) = self.db.execute(
            "SELECT id, profile FROM links WHERE client_id = ? AND service_id = ?",
            (client_id, service_id),
        ).fetchone()
        if current != profile and profile != "unknown":  # the alias file changed
            self.db.execute("UPDATE links SET profile = ? WHERE id = ?", (profile, link_id))
        return int(link_id)

    # ------------------------------------------------------------ questions

    def latest(self) -> datetime | None:
        """The twin's "now": the last moment anything was seen."""
        (at,) = self.db.execute("SELECT max(at) FROM observations").fetchone()
        return unstamp(at) if at else None

    def _live(self, at: datetime, forget: timedelta) -> dict[int, _Live]:
        """Every service seen inside the window, with everything seen of it.

        All sightings in the window count, not only the latest of each link:
        one classical connection keeps a service classical until it is forgotten.
        """
        window = (stamp(at - forget), stamp(at))
        keys = {
            sid: (mkey, port, transport, protocol)
            for sid, mkey, port, transport, protocol in self.db.execute(
                "SELECT s.id, m.key, s.port, s.transport, s.protocol"
                " FROM services s JOIN machines m ON m.id = s.machine_id"
            )
        }
        live: dict[int, _Live] = {}
        for sid, state, reason, grp, version in self.db.execute(
            "SELECT DISTINCT service_id, state, reason, grp, version FROM observations"
            " WHERE at > ? AND at <= ?",
            window,
        ):
            entry = live.get(sid)
            if entry is None:
                entry = live[sid] = _Live(keys[sid])
            entry.states.add(state)
            entry.reasons.add(reason)
            if grp:
                entry.groups.add(grp)
            if version:
                entry.versions.add(version)
        for sid, client, profile in self.db.execute(
            "SELECT l.service_id, l.client_id, l.profile FROM links l WHERE EXISTS ("
            " SELECT 1 FROM observations o WHERE o.link_id = l.id AND o.at > ? AND o.at <= ?)",
            window,
        ):
            live[sid].clients[client] = profile
            live[sid].profiles.add(profile)
        return live

    def snapshot(self, at: datetime, forget: timedelta) -> Snapshot:
        live = self._live(at, forget)
        labels = dict(self.db.execute("SELECT key, label FROM machines").fetchall())
        ids = {i: k for i, k in self.db.execute("SELECT id, key FROM machines")}
        certs = self._certificates(at, forget)
        services: dict[tuple[str, int, str, str], ServiceView] = {}
        links: set[tuple[str, tuple[str, int, str, str]]] = set()
        machines: dict[str, str] = {}
        profiles: dict[tuple[str, tuple[str, int, str, str]], str] = {}
        for sid, entry in live.items():
            mkey = entry.view_key[0]
            services[entry.view_key] = ServiceView(
                machine=labels[mkey],
                machine_key=mkey,
                port=entry.view_key[1],
                transport=entry.view_key[2],
                protocol=entry.view_key[3],
                state=combine(sorted(entry.states)),
                versions=tuple(sorted(entry.versions)),
                groups=tuple(sorted(entry.groups)),
                certificate=certs.get(sid),
                reasons=tuple(sorted(entry.reasons)),
                profiles=tuple(sorted(entry.profiles)),
            )
            machines[mkey] = labels[mkey]
            for client, profile in entry.clients.items():
                links.add((ids[client], entry.view_key))
                profiles[(ids[client], entry.view_key)] = profile
                machines[ids[client]] = labels[ids[client]]
        return Snapshot(at, machines, services, links, profiles)

    def _certificates(self, at: datetime, forget: timedelta) -> dict[int, str]:
        out: dict[int, str] = {}
        for sid, algorithm in self.db.execute(
            "SELECT service_id, signature_algorithm FROM certificates"
            " WHERE at > ? AND at <= ? ORDER BY at",
            (stamp(at - forget), stamp(at)),
        ):
            out[sid] = algorithm
        return out

    def every_name(self) -> list[tuple[str, str]]:
        """Every key, label, address and name ever recorded, as (text, kind): the whole history."""
        out = [(k, "address") for (k,) in self.db.execute("SELECT key FROM machines")]
        out += [(a, "address") for (a,) in self.db.execute("SELECT address FROM addresses")]
        out += [(n, "name") for (n,) in self.db.execute("SELECT name FROM names")]
        out += [(lb, "machine") for (lb,) in self.db.execute("SELECT label FROM machines")]
        return [(text, kind) for text, kind in out if text]

    def machines(self, at: datetime, forget: timedelta) -> list[MachineRow]:
        # Moments are fixed-width UTC text, so MIN and MAX order them correctly.
        # Group by service and by link first (small), then fold into machines.
        until = stamp(at)
        server_of = dict(self.db.execute("SELECT id, machine_id FROM services").fetchall())
        client_of = dict(self.db.execute("SELECT id, client_id FROM links").fetchall())
        seen: dict[int, tuple[str, str]] = {}

        def fold(machine_id: int, first: str, last: str) -> None:
            old = seen.get(machine_id)
            seen[machine_id] = (min(old[0], first), max(old[1], last)) if old else (first, last)

        for sid, first, last in self.db.execute(
            "SELECT service_id, MIN(at), MAX(at) FROM observations WHERE at <= ?"
            " GROUP BY service_id",
            (until,),
        ):
            fold(server_of[sid], first, last)
        for link_id, first, last in self.db.execute(
            "SELECT link_id, MIN(at), MAX(at) FROM observations"
            " WHERE link_id IS NOT NULL AND at <= ? GROUP BY link_id",
            (until,),
        ):
            fold(client_of[link_id], first, last)
        addresses: dict[int, list[str]] = {}
        for address, machine_id in self.db.execute("SELECT address, machine_id FROM addresses"):
            addresses.setdefault(machine_id, []).append(address)
        names: dict[int, list[str]] = {}
        for name, machine_id in self.db.execute("SELECT name, machine_id FROM names"):
            names.setdefault(machine_id, []).append(name)
        rows = []
        for machine_id, key, label, kind in self.db.execute(
            "SELECT id, key, label, kind FROM machines ORDER BY label"
        ):
            times = seen.get(machine_id)
            first = unstamp(times[0]) if times else None
            last = unstamp(times[1]) if times else None
            rows.append(
                MachineRow(
                    key,
                    label,
                    kind,
                    tuple(sorted(addresses.get(machine_id, []))),
                    tuple(sorted(names.get(machine_id, []))),
                    first,
                    last,
                    last is not None and at - forget < last <= at,
                )
            )
        return rows

    def find(self, text: str) -> list[tuple[str, int, str, str]]:
        """Services matching "label", "label:port", "address", "address:port" or a name."""
        host, _, port = text.rpartition(":")
        if not host or not port.isdigit():
            host, port = text, ""
        rows = self.db.execute(
            "SELECT DISTINCT m.key, s.port, s.transport, s.protocol FROM services s"
            " JOIN machines m ON m.id = s.machine_id"
            " LEFT JOIN addresses a ON a.machine_id = m.id"
            " LEFT JOIN names n ON n.machine_id = m.id"
            " WHERE (m.label = ? OR a.address = ? OR n.name = ? OR m.key = ?)"
            " AND (? = '' OR s.port = ?) ORDER BY s.port",
            (host, host, host, host, port, int(port) if port else 0),
        ).fetchall()
        return [(k, p, t, pr) for k, p, t, pr in rows]

    def dependents(
        self, service: tuple[str, int, str, str], at: datetime, forget: timedelta, depth: int = 5
    ) -> list[Dependent]:
        """Who depends on this service: its clients, then the clients of their services."""
        snap = self.snapshot(at, forget)
        by_service: dict[tuple[str, int, str, str], set[str]] = {}
        for client, svc in snap.links:
            by_service.setdefault(svc, set()).add(client)
        services_of: dict[str, list[tuple[str, int, str, str]]] = {}
        for svc in snap.services:
            services_of.setdefault(svc[0], []).append(svc)
        out: list[Dependent] = []
        seen = {service[0]}
        frontier = [(service, 1)]
        while frontier:
            svc, level = frontier.pop(0)
            if level > depth:
                continue
            name = snap.services[svc].name if svc in snap.services else f"{svc[0]}:{svc[1]}"
            for client in sorted(by_service.get(svc, ())):
                if client in seen:
                    continue
                seen.add(client)
                out.append(Dependent(snap.machines.get(client, client), level, name))
                frontier += [(s, level + 1) for s in services_of.get(client, [])]
        return out

    def facts(self, at: datetime, forget: timedelta) -> list[Facts]:
        live = self._live(at, forget)
        labels = dict(self.db.execute("SELECT key, label FROM machines").fetchall())
        kinds = dict(self.db.execute("SELECT key, kind FROM machines").fetchall())
        secrecy = {f"alias:{m.name}": m.secrecy_years for m in self.aliases.machines}
        out = []
        for entry in live.values():
            mkey, port, transport, protocol = entry.view_key
            out.append(
                Facts(
                    subject=f"{labels[mkey]} {protocol.upper()} {port}/{transport}",
                    state=combine(sorted(entry.states)),
                    reasons=frozenset(entry.reasons),
                    kind=kinds[mkey],
                    profiles=frozenset(entry.profiles),
                    secrecy_years=secrecy.get(mkey),
                )
            )
        return out

    def inventory(self, at: datetime, forget: timedelta) -> Inventory:
        """The twin as on one day, in the shape the report and the CBOM read.

        Only the leaf certificate is kept in the twin, so a probed service says
        its chain was not read whole (chain_complete False).
        """
        window = (stamp(at - forget), stamp(at))
        machine = {
            mid: (key, label)
            for mid, key, label in self.db.execute("SELECT id, key, label FROM machines")
        }
        first_address = dict(
            self.db.execute("SELECT machine_id, MIN(address) FROM addresses GROUP BY machine_id")
        )
        names: dict[int, set[str]] = {}
        for name, mid in self.db.execute("SELECT name, machine_id FROM names"):
            names.setdefault(mid, set()).add(name)
        service = {
            sid: (mid, port, transport, protocol)
            for sid, mid, port, transport, protocol in self.db.execute(
                "SELECT id, machine_id, port, transport, protocol FROM services"
            )
        }
        inventory = Inventory()
        assets: dict[int, Asset] = {}
        probes: dict[int, ProbeResult] = {}

        def asset(sid: int) -> Asset:
            if sid not in assets:
                mid, port, transport, protocol = service[sid]
                a = inventory.asset(first_address.get(mid) or machine[mid][1], transport, port)
                a.protocols.add(protocol)
                a.names |= names.get(mid, set())
                assets[sid] = a
            return assets[sid]

        for sid, state, reason, grp, version, source, probed, count in self.db.execute(
            "SELECT service_id, state, reason, grp, version, source, link_id IS NULL, count(*)"
            " FROM observations WHERE at > ? AND at <= ?"
            " GROUP BY service_id, state, reason, grp, version, source, link_id IS NULL",
            window,
        ):
            a = asset(sid)
            a.sources.add(source)
            a.states.extend([state] * count)
            a.reasons.add(reason)
            if grp:
                a.groups.add(grp)
            if version:
                a.versions.add(version)
            if probed:
                _, port, _, _ = service[sid]
                p = probes.setdefault(sid, ProbeResult(machine[service[sid][0]][1], port, None))
                p.address = first_address.get(service[sid][0])
                p.state = combine(sorted({p.state, state} if p.reason != "no_answer" else {state}))
                p.reason = reason
                p.group = p.group or grp
                if version == "TLS 1.3":
                    p.tls13 = True
                if version == "TLS 1.2":
                    p.tls12 = True
            else:
                a.connections += count
        for sid, client in self.db.execute(
            "SELECT l.service_id, l.client_id FROM links l WHERE EXISTS ("
            " SELECT 1 FROM observations o WHERE o.link_id = l.id AND o.at > ? AND o.at <= ?)",
            window,
        ):
            asset(sid).clients.add(first_address.get(client) or machine[client][1])
        for sid, subject, signature, key_algorithm, key_size, not_after, state in self.db.execute(
            "SELECT service_id, subject, signature_algorithm, key_algorithm, key_size, not_after,"
            " state FROM certificates WHERE at > ? AND at <= ? ORDER BY at",
            window,
        ):
            p = probes.setdefault(
                sid, ProbeResult(machine[service[sid][0]][1], service[sid][1], None)
            )
            expired = datetime.fromisoformat(not_after).astimezone(UTC) < at
            p.certificates = [
                CertificateInfo(subject, "", signature, key_algorithm, key_size, not_after,
                                expired, state)
            ]  # fmt: skip
            p.certificate_state = state
            p.chain_complete = False
        for sid, p in probes.items():
            asset(sid).probe = p
        inventory.sources = sorted({src for a in assets.values() for src in a.sources})
        return inventory

    def kinds(self) -> dict[str, str | None]:
        """Each machine's kind (atm, payroll...), by machine key."""
        return dict(self.db.execute("SELECT key, kind FROM machines").fetchall())

    def counts(self) -> dict[str, int]:
        return {
            table: self.db.execute(f"SELECT count(*) FROM {table}").fetchone()[0]  # noqa: S608
            for table in ("machines", "services", "links", "observations", "certificates")
        }


def _digest(s: Sighting) -> str:
    """The same sighting always gives the same digest, whatever the alias file says."""
    content = [stamp(s.at), s.source, s.server, s.port, s.transport, s.protocol, s.client,
               sorted(s.names), s.state, s.reason, s.group, s.version]  # fmt: skip
    return hashlib.sha256(json.dumps(content).encode()).hexdigest()
