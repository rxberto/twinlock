# Architecture

Twinlock is split in two layers, and the arrow only goes one way:

```mermaid
flowchart LR
  subgraph adapters["adapters: talk to the outside world"]
    F["capture<br/>pcap, pcapng, link and IP layers,<br/>TCP reassembly"]
    P["protocols<br/>TLS, SSH, QUIC Initial parsers"]
    R["report<br/>table and JSON"]
    PR["probe<br/>hellos, limiter, certificates"]
    O["inventory report and CBOM<br/>HTML, Markdown, CycloneDX"]
    DB["store<br/>the twin in SQLite, migrations"]
    API["api<br/>127.0.0.1 only, serves the interface"]
  end
  WEB["web/<br/>React interface: map, sheet, report"] --> API
  subgraph core["core: decide, never read"]
    H["handshake<br/>facts from a handshake"]
    V["verdict<br/>pq, classical or unknown, and why"]
    G["registry<br/>which algorithms resist a quantum computer"]
    T["targets and probe rules<br/>what may be contacted, what an answer means"]
    I["inventory<br/>one asset per service, urgency"]
    TW["twin<br/>sightings, identity, forgetting, changes"]
    PRI["priority<br/>score with its arithmetic"]
  end
  F --> S["scan<br/>the pipeline"]
  P --> S
  S --> V
  P --> H
  V --> H
  V --> G
  S --> R
  PR --> T
  S --> I
  PR --> I
  I --> O
  S --> DB
  PR --> DB
  DB --> TW
  DB --> PRI
  API --> DB
```

- **core** holds the rules. It never opens a file, a socket or a clock, so a verdict cannot depend on how bytes were read. `tests/unit/test_architecture.py` fails if a core module imports anything else.
- **adapters** turn the outside world into facts and verdicts back into text. Network data is untrusted here: parsers are fuzzed (`tests/unit/test_fuzz.py`) and every name is escaped before it reaches a terminal.
- **scan** wires them together: capture file, packets, TCP streams, handshakes, verdicts.

## Map of the code

| Path | What it does | Since |
|---|---|---|
| `src/twinlock/core/registry.py` | IANA TLS groups, SSH methods, TLS versions and alerts; which are post-quantum | 0.2 |
| `src/twinlock/core/handshake.py` | ClientHello, ServerHello, server flight and SSH KEXINIT as plain data | 0.2 |
| `src/twinlock/core/verdict.py` | The verdict rules for TLS (and QUIC) and SSH | 0.2 |
| `src/twinlock/adapters/capture/` | pcap/pcapng files, Ethernet/VLAN/loopback/cooked, IPv4/IPv6, TCP reassembly | 0.2 |
| `src/twinlock/adapters/protocols/` | TLS records and hellos, SSH KEXINIT, QUIC Initial decryption | 0.2 |
| `src/twinlock/adapters/report.py` | The table people read and the versioned JSON ([schema](../schema/scan-v1.json)) | 0.2 |
| `src/twinlock/scan.py` | The pipeline | 0.2 |
| `src/twinlock/core/targets.py` | The targets file and its brakes: what may be contacted | 0.3 |
| `src/twinlock/core/probe.py` | What a probe answer means; certificates as data | 0.3 |
| `src/twinlock/core/inventory.py` | Captures and probes joined into one asset per service; the urgency rule | 0.3 |
| `src/twinlock/adapters/probe/` | ClientHellos without keys, rate limiter, sockets, certificate parsing, probe JSON ([schema](../schema/probe-v1.json)) | 0.3 |
| `src/twinlock/adapters/inventory_report.py` | The report in Spanish, HTML and Markdown | 0.3 |
| `src/twinlock/adapters/cbom.py` | CycloneDX 1.6 export | 0.3 |
| `src/twinlock/sources.py` | Loads captures and probe files into one inventory | 0.3 |
| `src/twinlock/core/twin.py` | Sightings, aliases and identity (NAT included), forgetting, differences between two days | 0.4 |
| `src/twinlock/core/priority.py` | The weights file and the score that shows its arithmetic | 0.4 |
| `src/twinlock/adapters/store/` | The twin: SQLite file, numbered migrations, questions (dependents, snapshots, facts) | 0.4 |
| `src/twinlock/adapters/api.py` | Local read-only API ([contract](../schema/twin-api.json)) | 0.4 |
| `src/twinlock/bench.py` | The example bank: 201 machines, seeded, with known changes | 0.4 |
| `src/twinlock/twin_cli.py` | `twinlock twin` commands | 0.4 |
| `web/src/` | The interface in the browser: map, connections, sheet, open a capture, report (React, strict TypeScript, Vite) | 0.5 |
| `web/src/plan.ts` | The layered plan: groups of clients, services, bands; filters; who depends on a service | 0.5 |
| `web/src/i18n.ts` | Every word of the interface in Spanish and English, and each reason in plain words | 0.5 |
| `web/e2e/` | Browser tests (Playwright, axe) against the demo and `twinlock ui` | 0.5 |
| `scripts/web_demo_data.py` | The demo's data: what the API answers for the example bank | 0.5 |
| `src/twinlock/cli.py` | `twinlock` command line | 0.1 |

## Tests

| Folder | What it proves |
|---|---|
| `tests/scenarios/` | Every situation as data: a capture made by real stacks (Go, `x/crypto/ssh`, `quic-go`) plus a JSON with what Twinlock must say and a sentence on why. Adding a scenario needs no test code. Also: with the server's packets removed, nothing is judged. |
| `tests/unit/` | One piece at a time: QUIC key vectors from the RFCs, fuzzing, hand-made hostile captures, the layer rule. |
| `web/e2e/` | The interface in Chromium, on a desktop and at 390 px: the demo from the headline to the downloaded report, dropping a good and a corrupt capture, a server name made of HTML, axe with no serious problems, keyboard only, zero requests off the machine, a 500-service map dragged at 20 frames a second or better. Run with `make web-test`. |
| `tests/integration/` | The whole tool: the twin (idempotent imports, the bank's exact changes, forgetting, 10,000 links in under 200 ms per question, opening twins made by every earlier schema), the local API's defences, the command line, agreement with Wireshark's `tshark`, a 100 MB capture, the built package, probes against local Go servers ([`tools/testservers`](../../tools/testservers)), the CBOM against the official schema, and a search for key material in every output. |

The generator for the scenarios is in [`tools/fixtures`](../../tools/fixtures/README.md). Expected values never come from Twinlock's own reader.

## The interface

`twinlock ui` serves the built interface (`make web`, shipped inside the package) and the API from the same 127.0.0.1 address. The interface is a layered plan: who connects on the left, grouped by kind of link; each service with its lock on the right, most urgent first. See [the design choice](../design/README.md). The public demo is the same build reading the example bank from static files (`make web-demo`).

## The twin

The twin stores *sightings* (one handshake or one probe answer, with its date and source) and works everything else out from them. See [the twin](twin.md) for the data model, identity rules and the priority score.

## What comes next

Each piece is created in the phase that fills it, never as an empty folder:

| Piece | Phase |
|---|---|
| Simulator of post-quantum handshakes over different links | 6–7 |
| Migration plan with explanations | 8 |
