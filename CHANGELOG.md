# Changelog

All notable changes to Twinlock are documented here. The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and versions follow [Semantic Versioning](https://semver.org/).

## [Unreleased]

## [1.0.0] - 2026-12-08

The launch: Twinlock can be installed with one command, its releases are signed, and it has been through an hour of hostile inputs, a 1 GB capture and a dependency audit.

### Added

- `twinlock demo`: the example bank in your browser, from your own computer, with nothing to set up (`uvx twinlock demo`). Kept in a temporary folder that is removed when it stops.
- Releases to PyPI through Trusted Publishing (no stored password), every file signed with Sigstore and with its build provenance, and a container image on `ghcr.io/rxberto/twinlock` (command line only, as an unprivileged user, base images pinned by digest). Each release carries Twinlock's own SBOM (its dependencies) and CBOM ([its cryptography](docs/security/twinlock.cbom.json), which a test keeps in step with the code). How to check them: [docs/deploy.md](docs/deploy.md#checking-a-release).
- `scripts/fuzz.py` (`make fuzz`): hostile inputs on every way in (captures, probe files, every configuration file, the protocol readers, the local API), 30 minutes every week in CI. Before this release it ran for an hour and found three crashes, all fixed.
- Guides in English and Spanish: [the first five minutes](docs/guide/first-5-minutes.md), [every command](docs/guide/commands.md), [how it works](docs/guide/how-it-works.md), and [security and privacy](docs/security/faq.md), for the questions a security officer asks first.
- [A comparison with Zeek and tshark](docs/comparison/README.md) on the same 74 reference captures, with its caveats first, run again with `make compare`.
- [A page for organisations](docs/enterprise.md), with the example bank as a case and a first week, and launch drafts in `docs/launch`.
- CI: a dependency audit of every Python and web dependency (pip-audit, npm audit), every command of the README run on Ubuntu and macOS from a clean install, and a dry run of the release whenever the packaging changes.

### Changed

- The interface (FastAPI and Uvicorn) is now part of the base install; `twinlock[api]` still installs, and installs nothing more.
- The README starts with `uvx twinlock demo` and the five commands for your own network; the detail moved to the guides.

### Fixed

- A capture with a packet dated after the year 9999 stopped the twin with an error trace; it is now a clean error.
- An orbit file with an impossible date stopped `twinlock satellite` with an error trace; it is now a clean error.
- A learned model file with absurd numbers made `simulate --learned` crash; such a correction is now "not known".
- The leak test now also searches the twin file for key material.

## [0.8.0] - 2026-12-08

### Added

- `twinlock plan` and `GET /api/v1/plan`: the move to the hybrid key exchange (X25519MLKEM768) in waves, without any language model. Servers before their clients, links the simulator says would break fixed (and links it does not know checked) before the end that switches last, the highest priority first, at most `--budget` tasks per wave. Every task says why it is there and what it waits for. A test checks the order on 100 random networks.
- A comparison of machine learning with the simulator's formula on the lab's 48 runs, leaving one link profile out (`scripts/learning.py`, scikit-learn only at build time). A linear correction cuts the mean error on unseen profiles from 8.3% to 3.8%, so it ships as plain JSON with [a model card](docs/simulator/learning.md); `twinlock simulate --profile NAME --learned` shows it next to the formula's time. Verdicts still use the formula.
- `twinlock mcp`: a read-only Model Context Protocol server over stdio with six tools (summary, list_connections, get_connection, simulate_change, migration_plan, compare_dates), for any assistant on the same machine.
- `twinlock ask` and `twinlock ui --chat` (an "Ask" page): questions answered by Claude through the same read-only tools, with your own Anthropic credentials. Off by default. Every address and name is pseudonymised before it leaves the machine, and you can see the question as it will be sent and every request as it was sent. Each conversation has a spending cap; the cost of each answer is shown; figures that no tool gave are flagged.
- `make evals`: twenty questions about the example bank, with a server named like an instruction, a money cap and the cost per question. It spends money, so it never runs in CI.
- A one-minute video in Spanish for people who decide without reading code ([docs/assets/twinlock-explained-es.mp4](docs/assets/twinlock-explained-es.mp4)), linked from both READMEs. Its screens are the Spanish demo's and its figures the example bank's.
- New optional extra `agent` (`mcp`, MIT; `anthropic`, Apache-2.0). [docs/agent.md](docs/agent.md) explains all three.

## [0.7.0] - 2026-12-08

### Added

- `twinlock satellite`, `GET /api/v1/satellite` and a "Satellites" page in the interface and the public demo: for every network of the alias file that says where it is (`latitude`, `longitude`, `timezone`) and which satellites it uses, the day hour by hour. A low-orbit link (`orbits`) gets the satellites in view, whether a connection gets through today and after the change, why, and the cheapest remedy (short chain, session resumption, certificate compression, keeping the connection open). A geostationary link (`geo_longitude`) gets its distance and round trip.
- Orbits with SGP4 (the `sgp4` package, MIT), checked against Vallado's official test vectors. ORBCOMM's orbital elements are stored with Twinlock, with their date and a warning when they are more than 14 days old; `--elements` takes your own. Nothing is downloaded.
- An `orbcomm` link profile with its published rates (2,400 bit/s up, 4,800 bit/s down), and `timeout_s` on a network of the alias file: how long its machines wait.
- The simulator's changes can add session resumption or certificate compression.
- `twinlock quantum risk`: Mosca's inequality for each kind of data, against published scenarios with their sources (`examples/quantum.toml`).
- `twinlock quantum qkd`: key rate of each link of a quantum key distribution network, decoy-state BB84 over fibre as in Ma, Qi, Zhao and Lo (2005) and satellite key as measured by Micius; a made-up metropolitan example in `examples/qkd-metro.toml`.
- `twinlock quantum keyserver`: a simulated key server with the ETSI GS QKD 014 interface on 127.0.0.1, for testing applications.
- `docs/quantum.md`: post-quantum versus quantum, in plain words, with the security agencies' reservations about QKD.

### Changed

- The example bank's and `examples/aliases.toml`'s cash machines by satellite say where they are, so `twinlock satellite` has something to show.

## [0.6.0] - 2026-12-08

### Added

- `twinlock simulate` answers "what breaks if I change the cryptography?": for every link of the twin, or for one kind of link with `--profile`, how long a connection takes today and after the change (median and 95th percentile), the bytes each way, how often it fails, and whether it stays fine, gets slower or breaks, with the cause. `--json` for machines.
- Changes: hybrid X25519MLKEM768 key exchange, ML-DSA-44, -65 and -87 certificates, a long chain, client certificates, and middleboxes that drop ClientHellos split in two.
- Link profiles with their sources (fibre, ADSL, Wi-Fi, internet, 4G, 5G, low-orbit and geostationary satellite, narrowband satellite for machines), in `examples/links.toml`. Every number says if it was measured, modelled or assumed; `--links` replaces them.
- `GET /api/v1/simulate` in the local API, and a "What if I change it?" page in the interface and the public demo: the map marks each group as staying fine, slower or broken, and each case lists its inputs with their origin.
- A lab (`tools/lab`, `scripts/lab.py`): real Go TLS connections between two containers through Linux netem. The model is fitted on made-up links and checked on the eight shipped profiles; the comparison is in `docs/simulator/calibration.md`. A CI job runs the lab on every change.

### Changed

- The alias file accepts the link profiles `wifi`, `adsl`, `leo`, `geo` and `iot_satellite`; the priority weights give each an exposure. A plain `satellite` is simulated both as geostationary and as narrowband satellite; if the answers differ, it is "not known".
- In the example bank, half the cash machines by satellite use a narrowband satellite link.
- Dependabot no longer proposes TypeScript 7 until the tool that writes the interface's API types accepts it.

## [0.5.0] - 2026-12-08

### Added

- `twinlock ui` opens the twin in your browser, served from 127.0.0.1 only: a headline with the answer ("Of N connections, M need a new lock"), a map of who connects to what and with which lock, a sortable table of connections, a plain-language sheet for each service (what is going on, who holds it back, what to do, who uses it, its priority; the technical detail collapsed), the report to view and download, and a place to drop a capture and see what it holds. Spanish or English, as the browser asks; light and dark; keyboard-only; on a phone the list comes before the map.
- Locks differ by shape (closed, open, with a question mark), not only by colour.
- A public demo with the example bank, built with `make web-demo` and published to GitHub Pages from `main`. It reads no captures.
- The local API adds `GET /api/v1/report` (HTML or Markdown) and `POST /api/v1/scan`, which reads a dropped capture and keeps nothing; it needs the `X-Twinlock-Request` header and the API's own origin, and takes at most 100 MB.
- `make web`, `make ui`, `make web-test` and `make screenshots`. `make test-all` now runs the browser tests too.
- Browser tests (Playwright and axe) on a desktop and at 390 px, including a server name made of HTML, a corrupt capture, keyboard-only use, zero requests off the machine and a 500-service map.

### Changed

- In the example bank, the SMS gateway now fails its handshake instead of refusing the new lock, so the bank shows all three states.
- The API's services and links carry their identifier, reasons, client groups and link profiles, which the map needs.

## [0.4.0] - 2026-12-08

### Added

- `twinlock twin import SOURCES` keeps captures and probe files in a twin: one SQLite file on your machine, readable by its owner only. Importing the same file twice changes nothing.
- `twinlock twin changes --from DATE --to DATE` lists what changed between two dates: machines, services and links that appeared or went, and changes of state, protocol version, group and certificate.
- `twinlock twin depends TARGET` lists the machines that use a service, directly or through others.
- `twinlock twin priorities` orders services by what to change first: state x exposure x (years the data must stay secret + years the change takes), with the arithmetic and the origin of every number. The weights are in a file you can edit (`examples/weights.toml`).
- An alias file (`examples/aliases.toml`) says which addresses and names are one machine, which addresses hide many machines (NAT, never merged), and which networks are LAN, fibre, internet, 4G, 5G or satellite.
- What is not seen for 30 days (configurable) becomes inactive and stops counting; it comes back with its history if it is seen again.
- `twinlock twin bench` (and `make twin`) builds an example bank of 201 machines over two months with eleven known changes.
- `twinlock twin serve` starts a read-only local API on 127.0.0.1 for the interface of 0.5 (install with `twinlock[api]`); contract in `docs/schema/twin-api.json`.
- Probe files record when they were made (`generated`).

## [0.3.0] - 2026-12-08

### Added

- `twinlock probe --targets FILE` asks the servers you list which TLS versions they accept, whether they choose a post-quantum key exchange (and whether they accept one offered alone), and what their certificate chain uses (algorithm, key size, expiry). It sends ClientHellos with no key, so Twinlock still implements no cryptography.
- Safety brakes for probes: no targets file, no probe; networks larger than /24 are refused; at most one connection per second per target; `--only` must name a listed host; `--dry-run` shows the plan and sends nothing.
- Each target is asked twice by default (`--repeat`), so a load balancer that answers differently shows up as `classical` / `mixed` with every answer kept.
- `twinlock report SOURCES` writes a Spanish report (self-contained HTML or Markdown): a one-page summary with the five most urgent services, then a card per service with the fields of the Spanish post-quantum roadmap. What Twinlock cannot know is left "por completar", and the report says it certifies nothing.
- `twinlock cbom SOURCES` exports a CycloneDX 1.6 cryptographic bill of materials, validated against the official schema in the tests.
- Captures and probe files are joined into one inventory without duplicates; key exchange and certificate are shown as two separate axes.
- Versioned schema for probe files (`docs/schema/probe-v1.json`); hand-edited files with unknown values are refused.
- A test searches every file Twinlock writes for key material from its sources.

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

[Unreleased]: https://github.com/rxberto/twinlock/compare/v1.0.0...HEAD
[1.0.0]: https://github.com/rxberto/twinlock/compare/v0.8.0...v1.0.0
[0.8.0]: https://github.com/rxberto/twinlock/compare/v0.7.0...v0.8.0
[0.7.0]: https://github.com/rxberto/twinlock/compare/v0.6.0...v0.7.0
[0.6.0]: https://github.com/rxberto/twinlock/releases/tag/v0.6.0
[0.5.0]: https://github.com/rxberto/twinlock/releases/tag/v0.5.0
[0.4.0]: https://github.com/rxberto/twinlock/releases/tag/v0.4.0
[0.3.0]: https://github.com/rxberto/twinlock/releases/tag/v0.3.0
[0.2.0]: https://github.com/rxberto/twinlock/releases/tag/v0.2.0
[0.1.0]: https://github.com/rxberto/twinlock/releases/tag/v0.1.0
