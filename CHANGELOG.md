# Changelog

All notable changes to Twinlock are documented here. The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and versions follow [Semantic Versioning](https://semver.org/).

## [Unreleased]

## [0.2.0] - 2026-12-08

### Added

- `twinlock scan FILE` reads a pcap or pcapng capture and says, for every TLS, SSH and QUIC connection, whether the key exchange is post-quantum (`pq`), `classical` or `unknown`, and why: the server refused it, the client did not offer it, the protocol is too old, or the server's answer was not seen.
- `--json` output with a versioned schema (`docs/schema/scan-v1.json`).
- Works with Ethernet (with VLAN tags), macOS and BSD loopback, raw IP and Linux "any" captures, over IPv4 and IPv6; handles packets out of order, retransmissions, missing segments and captures that start or end in the middle of a connection.
- Recognises HelloRetryRequest, TLS 1.2 ServerKeyExchange, session resumption, Encrypted Client Hello (the visible name is marked as a cover) and pre-standard Kyber code points (marked `draft`).
- Handshakes that fail are reported as such, with the server's alert (`handshake_failure`, `protocol_version`…), and two hints point at the likely cause: a client that offers only post-quantum groups, or a ClientHello too large for one packet that got no answer. The size of each ClientHello and the number of packets it took are in the JSON.
- Server names and SSH banners are escaped before they reach the terminal.
- `make demo` scans an example capture of a small office (`examples/office.pcapng`).
- Documentation of the [architecture](docs/architecture/README.md), the [threat model](docs/security/threat-model.md) and the [sources](docs/research/sources.md).

## [0.1.0] - 2026-12-08

### Added

- `twinlock` command with `--version` and `--help`. It does not analyse networks yet.
- `make setup` installs everything on a clean macOS or Linux machine; `make check`, `make test-all`, `make fix` and `make demo` for daily work.
- Every change is tested automatically on Ubuntu and macOS, scanned with CodeQL, and dependencies are kept up to date by Dependabot.
- README in English and Spanish, each with a plain-words explanation and a detailed one.
- Contributing guide, security policy with private reporting, code of conduct, issue templates and citation file.

[Unreleased]: https://github.com/rxberto/twinlock/compare/v0.2.0...HEAD
[0.2.0]: https://github.com/rxberto/twinlock/releases/tag/v0.2.0
[0.1.0]: https://github.com/rxberto/twinlock/releases/tag/v0.1.0
