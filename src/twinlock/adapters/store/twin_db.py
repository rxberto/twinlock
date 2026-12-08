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
from twinlock.core.priority import Facts
from twinlock.core.twin import (
    Aliases,
    ServiceView,
    Sighting,
    Snapshot,
    combine,
    identify,
    profile_for,
)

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
    """A service on one day: the latest answer of each link and probe source."""

    view_key: tuple[str, int, str, str]
    latest: dict[str, tuple[str, str, str, str | None, str | None]] = field(default_factory=dict)
    clients: set[int] = field(default_factory=set)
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
        if version == 0 and self.db.execute("SELECT count(*) FROM sqlite_master").fetchone()[0]:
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
                server_id, warning = self._machine(s.server, s.names)
                if warning:
                    warnings.add(warning)
                service_id = self._service(server_id, s)
                link_id = None
                if s.client is not None:
                    client_id, warning = self._machine(s.client, ())
                    if warning:
                        warnings.add(warning)
                    link_id = self._link(
                        client_id, service_id, profile_for(self.aliases, s.client, s.server)
                    )
                cur = self.db.execute(
                    "INSERT OR IGNORE INTO observations (digest, at, source, service_id, link_id,"
                    " state, reason, grp, version) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                    (
                        _digest(s),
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
                            _digest(s) + ":certificate",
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

    def _machine(self, address: str, names: tuple[str, ...]) -> tuple[int, str | None]:
        identity = identify(self.aliases, address, names)
        key = identity.key
        if key.startswith("name:"):
            # A name-only sighting (a probe that did not resolve, or a shared
            # address): if that name already belongs to one machine, it is that one.
            rows = self.db.execute(
                "SELECT DISTINCT machine_id FROM names WHERE name = ?", (key[5:],)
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
        if key.startswith(("ip:", "alias:")):  # a shared address belongs to no one machine
            self.db.execute(
                "INSERT OR IGNORE INTO addresses (address, machine_id) VALUES (?, ?)",
                (address, machine_id),
            )
        for name in names:
            self.db.execute(
                "INSERT OR IGNORE INTO names (name, machine_id) VALUES (?, ?)", (name, machine_id)
            )
            if key.startswith(("ip:", "alias:")):
                self._absorb(f"name:{name}", machine_id)
        if key.startswith("ip:") and names:
            label = min(n for (n,) in self.db.execute(
                "SELECT name FROM names WHERE machine_id = ?", (machine_id,)))  # fmt: skip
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
            "UPDATE OR IGNORE names SET machine_id = ? WHERE machine_id = ?", (into, old)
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
        start, end = stamp(at - forget), stamp(at)
        keys = {
            sid: (mkey, port, transport, protocol)
            for sid, mkey, port, transport, protocol in self.db.execute(
                "SELECT s.id, m.key, s.port, s.transport, s.protocol"
                " FROM services s JOIN machines m ON m.id = s.machine_id"
            )
        }
        live: dict[int, _Live] = {}
        rows = self.db.execute(
            "SELECT o.service_id, o.link_id, o.source, o.at, o.state, o.reason, o.grp, o.version,"
            " l.client_id, l.profile FROM observations o LEFT JOIN links l ON l.id = o.link_id"
            " WHERE o.at > ? AND o.at <= ? ORDER BY o.at",
            (start, end),
        )
        for sid, link_id, source, when, state, reason, grp, version, client, profile in rows:
            entry = live.get(sid)
            if entry is None:
                entry = live[sid] = _Live(keys[sid])
            who = f"link:{link_id}" if link_id is not None else f"probe:{source}"
            entry.latest[who] = (when, state, reason, grp, version)  # rows come in time order
            if client is not None:
                entry.clients.add(client)
                entry.profiles.add(profile)
        return live

    def snapshot(self, at: datetime, forget: timedelta) -> Snapshot:
        live = self._live(at, forget)
        labels = dict(self.db.execute("SELECT key, label FROM machines").fetchall())
        ids = {i: k for i, k in self.db.execute("SELECT id, key FROM machines")}
        certs = self._certificates(at, forget)
        services: dict[tuple[str, int, str, str], ServiceView] = {}
        links: set[tuple[str, tuple[str, int, str, str]]] = set()
        machines: dict[str, str] = {}
        for sid, entry in live.items():
            answers = list(entry.latest.values())
            mkey = entry.view_key[0]
            services[entry.view_key] = ServiceView(
                machine=labels[mkey],
                machine_key=mkey,
                port=entry.view_key[1],
                transport=entry.view_key[2],
                protocol=entry.view_key[3],
                state=combine([a[1] for a in answers]),
                versions=tuple(sorted({a[4] for a in answers if a[4]})),
                groups=tuple(sorted({a[3] for a in answers if a[3]})),
                certificate=certs.get(sid),
            )
            machines[mkey] = labels[mkey]
            for client in entry.clients:
                links.add((ids[client], entry.view_key))
                machines[ids[client]] = labels[ids[client]]
        return Snapshot(at, machines, services, links)

    def _certificates(self, at: datetime, forget: timedelta) -> dict[int, str]:
        out: dict[int, str] = {}
        for sid, algorithm in self.db.execute(
            "SELECT service_id, signature_algorithm FROM certificates"
            " WHERE at > ? AND at <= ? ORDER BY at",
            (stamp(at - forget), stamp(at)),
        ):
            out[sid] = algorithm
        return out

    def machines(self, at: datetime, forget: timedelta) -> list[MachineRow]:
        # Moments are fixed-width UTC text, so MIN and MAX order them correctly.
        seen: dict[int, tuple[str, str]] = {}
        for machine_id, first, last in self.db.execute(
            "SELECT machine_id, MIN(at), MAX(at) FROM ("
            " SELECT s.machine_id, MIN(o.at) AS at FROM observations o"
            " JOIN services s ON s.id = o.service_id WHERE o.at <= ? GROUP BY s.machine_id"
            " UNION ALL SELECT s.machine_id, MAX(o.at) FROM observations o"
            " JOIN services s ON s.id = o.service_id WHERE o.at <= ? GROUP BY s.machine_id"
            " UNION ALL SELECT l.client_id, MIN(o.at) FROM observations o"
            " JOIN links l ON l.id = o.link_id WHERE o.at <= ? GROUP BY l.client_id"
            " UNION ALL SELECT l.client_id, MAX(o.at) FROM observations o"
            " JOIN links l ON l.id = o.link_id WHERE o.at <= ? GROUP BY l.client_id"
            ") GROUP BY machine_id",
            (stamp(at),) * 4,
        ):
            seen[machine_id] = (first, last)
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
            answers = list(entry.latest.values())
            out.append(
                Facts(
                    subject=f"{labels[mkey]} {protocol.upper()} {port}/{transport}",
                    state=combine([a[1] for a in answers]),
                    reasons=frozenset(a[2] for a in answers),
                    kind=kinds[mkey],
                    profiles=frozenset(entry.profiles),
                    secrecy_years=secrecy.get(mkey),
                )
            )
        return out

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
