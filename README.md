<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/assets/banner-dark.svg">
    <img src="docs/assets/banner-light.svg" alt="Twinlock: test the switch on a copy of your network" width="100%">
  </picture>
</p>

<p align="center">
  <a href="https://github.com/rxberto/twinlock/actions/workflows/ci.yml"><img alt="CI" src="https://github.com/rxberto/twinlock/actions/workflows/ci.yml/badge.svg?branch=main"></a>
  <a href="https://scorecard.dev/viewer/?uri=github.com/rxberto/twinlock"><img alt="OpenSSF Scorecard" src="https://api.scorecard.dev/projects/github.com/rxberto/twinlock/badge"></a>
  <a href="LICENSE"><img alt="License: Apache 2.0" src="https://img.shields.io/badge/license-Apache%202.0-blue"></a>
  <img alt="Python 3.12+" src="https://img.shields.io/badge/python-3.12%2B-blue">
  <img alt="Status: early development" src="https://img.shields.io/badge/status-early%20development-orange">
</p>

<p align="center"><b>English</b> · <a href="README.es.md">Español</a></p>

**Twinlock builds a digital twin of your network and tells you which connections will break when you switch to post-quantum cryptography, before you switch.**

> [!NOTE]
> Early development. Today Twinlock installs, runs and is tested on every change, but it does not analyse networks yet. The [status table](#status) shows what comes next.

## Try it

After `make setup` (see [Install](#install)). If uv was not installed before, open a new terminal first, or use `make demo`.

```console
$ uv run twinlock --version
0.1.0
$ uv run twinlock --help
usage: twinlock [-h] [--version]

Twinlock builds a digital twin of your network and tells you which connections
will break when you switch to post-quantum cryptography.

options:
  -h, --help  show this help message and exit
  --version   show program's version number and exit

Early development: only --version and --help work for now.
```

## Install

You need `git`, `make` and `curl` on macOS or Linux. `make setup` installs [uv](https://docs.astral.sh/uv/) in `~/.local/bin` if you do not have it (its installer may add that folder to your shell profile). uv brings the right Python (3.12 or newer) and puts the dependencies in the project's `.venv` folder.

```bash
git clone https://github.com/rxberto/twinlock.git
cd twinlock
make setup
make demo
```

`make demo` prints the version. There is no package on PyPI yet.

## In plain words

Everything you do online is protected by locks made of maths. Future quantum computers will be able to open most of today's locks, so every company has to change them for new, stronger ones. Two things make that hard:

- **Nobody knows where all the locks are.** A big network has thousands of connections, and each one picks its lock when it starts.
- **The new locks are much bigger.** On a fast fibre line nobody notices. On a satellite link or an old cash machine, the bigger lock may not fit through, and the connection never starts.

Twinlock watches how your connections start, makes a copy of your network on your own computer, tries the new locks on the copy, and tells you what would break and what to change first. Your real network is never touched.

## In detail

```mermaid
flowchart LR
  A["Watch<br/>what each connection<br/>really negotiates"] --> B["Copy<br/>the network into<br/>a digital twin"]
  B --> C["Switch<br/>the cryptography<br/>in the copy"]
  C --> D["Plan<br/>what to change first<br/>and what would break"]
```

1. **Watch** (0.2). A passive reader for `pcap`/`pcapng` captures parses TLS handshakes and records, per client and server pair, the key exchange groups offered in the ClientHello and the one chosen in the ServerHello (for example the hybrid `X25519MLKEM768` against classical `x25519`). Every connection gets one of three labels: `pq`, `classical` or `unknown`. A connection is only `pq` when the server's answer was seen; when in doubt it is `unknown`.
2. **Inventory** (0.3). Optional active probes, only against hosts you list, fetch what passive capture cannot see in TLS 1.3, such as certificate signature algorithms, and export a cryptographic bill of materials (CBOM).
3. **Copy** (0.4). Hosts, links and dependencies live in a single SQLite file, with history, so you can see what changed between two captures.
4. **Switch** (0.6–0.7). A simulator replays each handshake with post-quantum sizes over the link it runs on (fibre, 4G, satellite, quantum key distribution) and flags fragmentation, timeouts and MTU problems.
5. **Plan** (0.8). A migration order with the reason for each step. An optional AI assistant explains the plan; it only sees pseudonymised data and never computes the numbers.

Why size matters: an ML-DSA-65 signature is 3,309 bytes ([FIPS 204](https://doi.org/10.6028/NIST.FIPS.204), table 2) and an ML-KEM-768 public key 1,184 bytes ([FIPS 203](https://doi.org/10.6028/NIST.FIPS.203), table 3). The ECDSA P-256 signature and X25519 public key they replace are about 72 and 32 bytes.

Rules the code follows: every number shown says whether it was `measured`, `modelled` or `assumed`; only handshake metadata is stored, never payloads or key values; nothing leaves your machine and there is no telemetry. Test expectations come from other TLS stacks (Go, OpenSSL) or `tshark`, never from Twinlock's own output.

## What it will not do

- Break encryption, or read what your connections carry. It only looks at the opening handshake.
- Send your data anywhere. Everything runs on your machine.
- Change your network. It proposes; you decide.
- Certify compliance with any standard.

Only use it on networks you own or have written permission to analyse.

## Status

<!-- status:start -->
**0 of 9 milestones done.**

| Version | Milestone | Status |
|---|---|---|
| 0.1.0 | Foundations | **In review** |
| 0.2.0 | Sensor | **In progress** |
| 0.3.0 | Inventory | Planned |
| 0.4.0 | Twin | Planned |
| 0.5.0 | Interface | Planned |
| 0.6.0 | Simulator | Planned |
| 0.7.0 | Satellites and quantum | Planned |
| 0.8.0 | Learning and agent | Planned |
| 1.0.0 | Launch | Planned |
<!-- status:end -->

## Contributing

Ideas, questions and bug reports are welcome, in English or Spanish, in [Issues](https://github.com/rxberto/twinlock/issues) and [Discussions](https://github.com/rxberto/twinlock/discussions). [CONTRIBUTING.md](CONTRIBUTING.md) explains how to set up, test and propose a change in one page. Security problems go through [SECURITY.md](SECURITY.md), not public issues. The detailed plan is in [docs/plan](docs/plan/PLAN.md) (in Spanish).

Most of the code is written with [Claude Code](https://claude.com/claude-code). Before anything reaches `main` it has to pass CI on Ubuntu and macOS, CodeQL and an independent review against the phase's acceptance criteria; the maintainer steers the plan and reviews the result. The instructions it follows are in [CLAUDE.md](CLAUDE.md).

## License

[Apache 2.0](LICENSE). If you use Twinlock in research, [CITATION.cff](CITATION.cff) says how to cite it.
