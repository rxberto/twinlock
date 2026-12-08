"""The example bank: about 200 machines, the same every time (fixed seed).

A head office, four branches, cash machines on 4G and by satellite, and
outside providers, all with .example names and documentation addresses.
Month 1 is October 2026, month 2 November 2026, month 3 December 2026. Between
months 1 and 2 a known set of things change (CHANGES_1_TO_2), so the twin's
answer to "what changed?" can be checked exactly. In month 3 one cash
machine that disappeared comes back.

It is the scenario of every later phase: change it only on purpose.
"""

import random
from datetime import UTC, datetime, timedelta

from twinlock.core.twin import CertificateFact, Change, Sighting

SEED = 7

ALIASES = """\
# Alias file of the example bank (twinlock twin bench).

[[network]]
cidr = "198.51.100.0/24"
name = "head office"
profile = "lan"

[[network]]
cidr = "192.0.2.0/24"
name = "branches"
profile = "fibre"

[[network]]
cidr = "203.0.113.0/26"
name = "cash machines on 4G"
profile = "4g"
kind = "atm"

[[network]]
cidr = "203.0.113.64/28"
name = "cash machines by satellite"
profile = "satellite"
kind = "atm"
latitude = 40.4168
longitude = -3.7038
timezone = "Europe/Madrid"
geo_longitude = -30.0  # a geostationary satellite at 30 degrees west

[[network]]
cidr = "203.0.113.80/28"
name = "remote cash machines on narrowband satellite"
profile = "iot_satellite"
kind = "atm"
# Where they are and which low-orbit satellites they use (the simulator's hours).
latitude = 40.4168
longitude = -3.7038
timezone = "Europe/Madrid"
orbits = "orbcomm"
timeout_s = 60  # set long: at 2,400 bit/s a handshake already takes seconds

[[network]]
cidr = "203.0.113.192/27"
name = "providers"
profile = "internet"
kind = "provider"

[[machine]]
name = "payroll.example"
addresses = ["198.51.100.12"]
names = ["payroll.example"]
kind = "payroll"

[[machine]]
name = "mail.example"
addresses = ["198.51.100.11"]
names = ["mail.example"]
kind = "mail"

[[machine]]
name = "atm-switch.example"
addresses = ["198.51.100.20"]
names = ["atm-switch.example"]
kind = "atm"
"""

PQ_TLS: "Verdict" = ("pq", "ok", "X25519MLKEM768", "TLS 1.3")
SERVER_REFUSES = ("classical", "server", "x25519", "TLS 1.3")
CLIENT_DOES_NOT_ASK = ("classical", "client", "secp256r1", "TLS 1.3")
TLS12 = ("classical", "old_protocol", "x25519", "TLS 1.2")
PQ_SSH = ("pq", "ok", "mlkem768x25519-sha256", "SSH 2.0")
FAILS = ("unknown", "failed", None, "TLS 1.3")  # the server answers with an alert

# name, address, protocol, port, verdict
HEAD_OFFICE = [
    ("intranet.example", "198.51.100.10", "tls", 443, PQ_TLS),
    ("mail.example", "198.51.100.11", "tls", 993, SERVER_REFUSES),
    ("payroll.example", "198.51.100.12", "tls", 443, TLS12),
    ("printer.example", "198.51.100.13", "tls", 443, CLIENT_DOES_NOT_ASK),
    ("files.example", "198.51.100.14", "ssh", 22, PQ_SSH),
    ("hr.example", "198.51.100.15", "tls", 443, SERVER_REFUSES),
    ("vpn.example", "198.51.100.16", "tls", 443, PQ_TLS),
    ("atm-switch.example", "198.51.100.20", "tls", 443, SERVER_REFUSES),
]
PROVIDERS = [
    (f"{name}.example", f"203.0.113.{200 + n}", "tls", 443, verdict)
    for n, (name, verdict) in enumerate([
        ("tax-office", TLS12), ("card-network", SERVER_REFUSES), ("cloud-backup", PQ_TLS),
        ("market-data", SERVER_REFUSES), ("sms-gateway", FAILS), ("mail-relay", PQ_TLS),
        ("id-check", SERVER_REFUSES), ("payments", PQ_TLS), ("insurer", TLS12),
        ("auditor", SERVER_REFUSES),
    ])
]  # fmt: skip
BRANCH_SERVERS = [(f"branch{b + 1}.example", f"192.0.2.{64 * b + 1}") for b in range(4)]
NEW_IN_MONTH_2 = ("branch5.example", "198.51.100.30")
GONE_IN_MONTH_2 = ["203.0.113.87", "203.0.113.88", "203.0.113.89"]
BACK_IN_MONTH_3 = "203.0.113.87"
MONTHS = {1: datetime(2026, 10, 1, tzinfo=UTC), 2: datetime(2026, 11, 1, tzinfo=UTC),
          3: datetime(2026, 12, 1, tzinfo=UTC)}  # fmt: skip
INTRANET_CERTIFICATE = CertificateFact(
    "CN=intranet.example", "ecdsa-with-SHA256", "ecdsa", 256, "2027-06-30T00:00:00+00:00",
    "classical",
)  # fmt: skip


def end_of(month: int) -> datetime:
    """The moment to look at the twin for a month (its last second)."""
    nxt = MONTHS.get(month + 1, MONTHS[month] + timedelta(days=31))
    return nxt - timedelta(seconds=1)


def _links(rng: random.Random) -> list[tuple[str, int]]:
    """(client address, index into SERVERS): who talks to whom. Same every month."""
    servers = [s[0] for s in HEAD_OFFICE]
    pairs = []
    for host in range(100, 174):  # 74 office computers
        pc = f"198.51.100.{host}"
        pairs += [(pc, servers.index("intranet.example")), (pc, servers.index("mail.example"))]
        for name in rng.sample(["payroll.example", "printer.example", "files.example",
                                "hr.example", "vpn.example"], 2):  # fmt: skip
            pairs.append((pc, servers.index(name)))
    for b in range(4):  # 11 computers per branch use their branch server, intranet and mail
        for host in range(64 * b + 10, 64 * b + 21):
            pc = f"192.0.2.{host}"
            pairs += [(pc, len(HEAD_OFFICE) + len(PROVIDERS) + b),
                      (pc, servers.index("intranet.example")),
                      (pc, servers.index("mail.example"))]  # fmt: skip
        pairs.append((BRANCH_SERVERS[b][1], servers.index("files.example")))
    atms = [f"203.0.113.{h}" for h in range(10, 50)] + [f"203.0.113.{h}" for h in range(70, 90)]
    pairs += [(atm, servers.index("atm-switch.example")) for atm in atms]
    for n in range(len(PROVIDERS)):  # each provider is used by one or two office servers
        for client in rng.sample(["198.51.100.11", "198.51.100.12", "198.51.100.15",
                                  "198.51.100.20"], 1 + n % 2):  # fmt: skip
            pairs.append((client, len(HEAD_OFFICE) + n))
    return pairs


Verdict = tuple[str, str, str | None, str]  # state, reason, group, version


def _servers(month: int) -> list[tuple[str, str, str, int, Verdict]]:
    office = list(HEAD_OFFICE)
    if month >= 2:
        office[1] = ("mail.example", "198.51.100.11", "tls", 993, PQ_TLS)
        office[2] = ("payroll.example", "198.51.100.12", "tls", 443, SERVER_REFUSES)
    branches = [(n, a, "tls", 443, SERVER_REFUSES) for n, a in BRANCH_SERVERS]
    return office + PROVIDERS + branches


def generate(month: int, seed: int = SEED) -> list[Sighting]:
    """Every handshake seen in one month, plus the monthly probe of the intranet."""
    if month not in MONTHS:
        raise ValueError("the example bank has months 1, 2 and 3")
    # Example data only: a seeded, repeatable generator, not one for secrets.
    topology = random.Random(seed)  # noqa: S311
    when = random.Random(seed * 100 + month)  # noqa: S311
    start = MONTHS[month]
    servers = _servers(month)
    source = f"bank-{start:%Y-%m}.pcapng"
    out = []
    for client, index in _links(topology):
        if (
            month >= 2
            and client in GONE_IN_MONTH_2
            and not (month == 3 and client == BACK_IN_MONTH_3)
        ):
            continue
        name, address, protocol, port, (state, reason, group, version) = servers[index]
        at = start + timedelta(days=1 + when.randrange(5), seconds=when.randrange(86_400))
        out.append(Sighting(at, source, address, port, "tcp", protocol, client, (name,),
                            state, reason, group, version))  # fmt: skip
    probe = f"probe-{start:%Y-%m}.json"
    at = start + timedelta(days=7)
    out.append(Sighting(at, probe, "198.51.100.10", 443, "tcp", "tls", None, ("intranet.example",),
                        *PQ_TLS, certificate=INTRANET_CERTIFICATE))  # fmt: skip
    if month >= 2:
        name, address = NEW_IN_MONTH_2
        out.append(Sighting(at, probe, address, 443, "tcp", "tls", None, (name,), *SERVER_REFUSES))
    return out


def _gone() -> list[Change]:
    out = []
    for atm in GONE_IN_MONTH_2:
        out += [Change("machine_gone", atm),
                Change("link_gone", f"{atm} -> atm-switch.example TLS 443/tcp")]  # fmt: skip
    return out


# What a twin must report between the end of month 1 and the end of month 2.
CHANGES_1_TO_2 = sorted([
    Change("state_changed", "mail.example TLS 993/tcp", "classical", "pq"),
    Change("group_changed", "mail.example TLS 993/tcp", "x25519", "X25519MLKEM768"),
    Change("version_changed", "payroll.example TLS 443/tcp", "TLS 1.2", "TLS 1.3"),
    Change("machine_appeared", "branch5.example"),
    Change("service_appeared", "branch5.example TLS 443/tcp"),
    *_gone(),
])  # fmt: skip
