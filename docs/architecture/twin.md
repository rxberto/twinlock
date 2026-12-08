# The twin

`twinlock twin` keeps what Twinlock has seen of a network in one SQLite file (`twin.db` by default) on your machine, and answers three questions: what depends on this service, what changed between two dates, and what to change first.

## What is stored

```mermaid
erDiagram
  machines ||--o{ addresses : "seen at"
  machines ||--o{ names : "answers for"
  machines ||--o{ services : runs
  machines ||--o{ links : "is the client of"
  services ||--o{ links : "is used through"
  services ||--o{ observations : "was seen in"
  links ||--o{ observations : "carried"
  observations ||--o| certificates : "showed"
  link_profiles ||--o{ links : "describes"
```

- **observations** are the only facts. Each one is a sighting: one handshake in a capture, or one probe answer, with its moment, its source file, the verdict (`pq`, `classical`, `unknown`), the reason, the group and the protocol version. A SHA-256 digest of all of that is unique, so importing the same file twice adds nothing.
- **machines, services and links** are who took part. Their state on a given day is never stored: it is worked out from the observations, so the same sightings always give the same twin.
- **link_profiles** say how exposed a link is: `lan`, `fibre`, `internet`, `4g`, `5g`, `satellite` or `unknown`, from the networks in the alias file.
- **certificates** keep the leaf's subject, algorithms, key size and expiry date when a probe read them. Never the key or the signature.

The schema changes only through numbered migrations (`src/twinlock/adapters/store/migrations.py`). A twin made by any earlier version opens with this one without losing data; a twin from a newer version is refused, never rewritten.

## Who is who

Without an alias file, a machine is its address. A name seen on it (the SNI of a handshake, the target of a probe) is a label, because one address can serve many names and any client can send any SNI. So only a probe, which resolved the name itself, can merge a machine first seen only by name with its address, and a machine's label prefers names a probe confirmed. A machine known only by a name (behind a shared address, or a probe target that did not resolve) is shown as `name (name only)`, so it never looks like the machine at an address.

The alias file ([example](../../examples/aliases.toml)) corrects that:

- `[[machine]]` gathers addresses and names into one machine (a name a client sent only counts for a machine with no addresses, or behind a shared address; otherwise Twinlock warns and keeps them apart), gives it a kind (`atm`, `payroll`...) and, if you know it, how many years its data must stay secret.
- `[[network]]` gives a range a link profile and a kind.
- `shared` lists addresses with many machines behind them (NAT, proxies). Behind them only names tell machines apart: every name is a different machine, Twinlock never merges them, and a machine never takes a name the alias file gives to another. Giving the same address to two machines without listing it here is an error, and an address that answers for another machine's names produces a warning.

## Forgetting

What has not been seen for `forget.after_days` days (30 by default) is inactive: it stops counting in every answer, but its history stays, and it comes back with it if it is seen again. A twin that only grows ends up lying.

On a given day, every sighting inside that window counts. A service is `pq` only if every one of them is `pq`; one `classical` sighting makes it `classical` until it is forgotten, and anything else is `unknown`. This shows an improvement a little later, but never calls post-quantum what was seen classical a few days ago.

The alias file is applied when sightings are imported. To change who is who in an existing twin, import the same sources again into a new one.

## What to change first

```text
score = state x exposure x (years the data must stay secret + years the change takes)
```

This follows the idea of Mosca's inequality: data recorded today is at risk if it must stay secret for longer than the time left before a quantum computer can read it, minus the time it takes to change the system.

| Term | Where it comes from |
|---|---|
| state | `classical` 1, `unknown` 0.5, `pq` 0 |
| exposure | the most exposed link profile among the service's active clients: a satellite link (1.0) can be recorded more easily than a cable in a locked room (0.2). A link takes the profile of its most exposed end, in the order lan, fibre, internet, 4g, 5g, satellite |
| years secret | the machine's `secrecy_years` in the alias file, else its kind in the weights file, else the default (5) |
| years to change | from the verdict's reason: a server setting (0.5), every client (1), the protocol itself (2); plus 2 for cash machines in the street |

Every value is an assumption, marked `assumed`, and lives in a file you can edit ([defaults](../../examples/weights.toml)). Every score prints its arithmetic:

```text
 1. atm-switch.example TLS 443/tcp: 12.5
    1 (classical) x 1 (satellite link) x (10 years secret [default weights, kind atm] + 2.5 years to change [default weights, reason server + 2 for kind atm]) = 12.5
```

## The local API

`twinlock twin serve` starts a read-only API for the interface of version 0.5 ([contract](../schema/twin-api.json)). It needs `pip install twinlock[api]`. It listens on 127.0.0.1 only, refuses foreign `Host` and `Origin` headers and anything but GET; see the [threat model](../security/threat-model.md).

## The example bank

`twinlock twin bench` builds a bank with a fixed seed: 201 machines (head office on the LAN, branches on fibre, cash machines on 4G and on satellite, ten providers over the internet) over October and November 2026, with exactly eleven known changes between the two months. All names are `.example` and all addresses are documentation addresses. The following phases use it as their scenario.
