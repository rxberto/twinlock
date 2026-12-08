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
  <a href="https://pypi.org/project/twinlock/"><img alt="Version 1.0" src="https://img.shields.io/badge/version-1.0-orange"></a>
</p>

<p align="center"><b>English</b> · <a href="README.es.md">Español</a></p>

**Twinlock builds a digital twin of your network and tells you which connections will break when you switch to post-quantum cryptography, before you switch.**

<p align="center"><a href="docs/assets/twinlock-explained-es.mp4"><img src="docs/assets/video-poster-es.jpg" alt="One-minute video, in Spanish: what Twinlock is and why it matters, without jargon" width="640"></a><br><sub>What it does, in one minute and without jargon (video in Spanish, 9 MB). Every screen is from the demo and every figure from the example bank.</sub></p>

## Try it in one minute

```bash
uvx twinlock demo
```

That opens an invented bank of 201 machines in your browser, from your own computer: nothing to set up, nothing sent anywhere, nothing kept when you stop it. It needs [uv](https://docs.astral.sh/uv/getting-started/installation/); with Docker or `pip` instead, see [Install](#install). Or look at the [online demo](https://rxberto.github.io/twinlock/) without installing anything.

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/assets/ui-map-dark.jpg">
    <img src="docs/assets/ui-map-light.jpg" alt="The map of the example bank: the headline says that of 505 connections, 202 need a new lock; on the left, groups of computers and cash machines by kind of link; on the right, each service with an open, closed or question-mark lock, joined by bands as wide as their connections" width="800">
  </picture>
</p>

## Your own network in five minutes

```bash
pip install twinlock          # needs Python 3.12+; or: uv tool install twinlock (brings its own)
sudo tcpdump -i en0 -w my-network.pcap 'tcp port 443 or tcp port 22 or udp port 443'   # a few minutes, then Ctrl-C
twinlock scan my-network.pcap                          # which connections are post-quantum, and who holds the rest back
twinlock report my-network.pcap -o report.html         # a report to show (in Spanish)
twinlock twin import my-network.pcap && twinlock ui    # remember it, and see it as a map
```

The capture never leaves your machine. Step by step, with what to look for: [the first five minutes](docs/guide/first-5-minutes.md).

<p align="center"><img src="docs/assets/scan-demo.svg" alt="twinlock scan on the example capture: 2 post-quantum, 4 classical and 2 unknown connections, one of them a failed handshake and one an offer dropped for being too large" width="700"></p>

## What it does

- **Watch:** reads TLS, SSH and QUIC handshakes in a capture and gives each connection a verdict: post-quantum, classical (and who holds it back) or not known.
- **Ask your servers:** `twinlock probe` asks only the servers you list which key exchange and certificates they accept.
- **Inventory:** a report for whoever decides and a standard CycloneDX CBOM.
- **Remember:** a twin of your network on your computer that knows what changed, what depends on what, and what to change first.
- **What if:** predicts, for every link, whether a change keeps working, gets slower or breaks, even hour by hour on a satellite link.
- **Plan:** the migration in waves, servers first, without any AI.
- **Ask:** your questions in your own words, through any AI assistant or through Claude, with every name pseudonymised, only if you turn it on.

Every command, with pictures: [command by command](docs/guide/commands.md). How each part works and how it is tested: [how it works](docs/guide/how-it-works.md). Next to Zeek and tshark on the same captures: [the comparison](docs/comparison/README.md). For organisations, with an example case and a first week: [Twinlock for organisations](docs/enterprise.md).

## In plain words

Everything you do online is protected by locks made of maths. Future quantum computers will be able to open most of today's locks, so every company has to change them for new, stronger ones. Two things make that hard:

- **Nobody knows where all the locks are.** A big network has thousands of connections, and each one picks its lock when it starts.
- **The new locks are much bigger.** On a fast fibre line nobody notices. On a satellite link or an old cash machine, the bigger lock may not fit through, and the connection never starts.

Twinlock listens to how your connections start, asks the servers you name what their locks are like, and keeps a copy of your network on your own computer that remembers what changed, tells you what to change first and draws it as a map. It also tries the new locks on the copy and tells you which connections would get slower or break, before you touch anything, and in what order to change them. If you want, you can ask it questions in your own words. The copy never touches your real network; the only thing that does is the optional probe, and only on the servers you list.

## What leaves your network?

Nothing, unless you ask for it. Twinlock reads files you give it and keeps its twin in one file on your computer; the interface listens on 127.0.0.1 only and loads nothing from the internet; there is no telemetry. Two things reach the outside, both off until you use them: `twinlock probe`, only to the servers you list, and the chat, which sends Anthropic pseudonymised questions with your own account. It never decrypts what connections carry and never stores key values. The questions a security officer asks, answered: [security and privacy](docs/security/faq.md).

## Install

| How | Command | Then |
|---|---|---|
| [uv](https://docs.astral.sh/uv/) | `uv tool install twinlock` | `twinlock --help` |
| pip (Python 3.12+) | `pip install twinlock` | `twinlock --help` |
| Docker (command line only) | `docker run --rm -v "$PWD:/data" ghcr.io/rxberto/twinlock scan my-network.pcap` | |
| From the source | `git clone https://github.com/rxberto/twinlock.git && cd twinlock && make setup && make demo` | [CONTRIBUTING.md](CONTRIBUTING.md) |

macOS and Linux. The AI chat and the MCP server need `pip install 'twinlock[agent]'`. Every release is signed, with its provenance, the SBOM of what it depends on and the CBOM of the cryptography it uses: [checking a release](docs/deploy.md#checking-a-release).

## Limits

- It reads captures; it does not capture live traffic yet.
- In TLS 1.3 the certificate is encrypted in a capture; signatures are seen with `twinlock probe`, only on the servers you list.
- Probes speak TLS over TCP; SSH and QUIC are only seen in captures. If a server only accepts a post-quantum group that Python's `ssl` does not offer, the probe cannot read its certificate chain. With Python 3.12 only the leaf certificate is read (the report says so). A name that resolves to several addresses is probed at the first one only.
- The report follows the fields of the Spanish roadmap, but they could not be checked against the current version of the document.
- With Encrypted Client Hello the visible name is a cover; Twinlock marks it `(ECH)`.
- A QUIC handshake that fails shows as "no answer" (its alert travels in a frame Twinlock does not read yet), and the packet-size hint covers TLS over TCP only.
- The twin's weights are assumptions, not measurements; change them to fit your organisation. Link profiles (fibre, 4G, satellite) come from the networks you declare, not from the traffic.
- The simulator's times are modelled, typically 10–14% shorter than the lab's on links under 50 ms. It does not count the CPU time of ML-DSA or ML-KEM, and does not model SSH yet (it says "not known").
- Satellite hours ignore weather, fading at low elevation, handover between satellites and the store-and-forward messaging narrowband constellations often use. Stored orbits go out of date within days: bring your own with `--elements`.
- The QKD model and key server are for planning and testing; neither is a quantum device or a secure key store.
- The interface's words are in Spanish and English; the report it shows is in Spanish. The public demo cannot read captures (use `twinlock ui` on your machine for that).
- The chat's answers come from a language model: they can be wrong even when every figure is right. Its evals spend money, so they are not run on every change.
- It does not break encryption or read what connections carry, send data anywhere (unless you turn the chat on, and then only pseudonymised), change your network, or certify compliance with any standard.

Only use it on networks you own or have written permission to analyse.

## Status

<!-- status:start -->
**5 of 9 milestones done.**

| Version | Milestone | Status |
|---|---|---|
| 0.1.0 | Foundations | **Done** |
| 0.2.0 | Sensor | **Done** |
| 0.3.0 | Inventory | **Done** |
| 0.4.0 | Twin | **Done** |
| 0.5.0 | Interface | **Done** |
| 0.6.0 | Simulator | **In review** |
| 0.7.0 | Satellites and quantum | **In review** |
| 0.8.0 | Learning and agent | **In review** |
| 1.0.0 | Launch | **In review** |
<!-- status:end -->

## Contributing

Ideas, questions and bug reports are welcome, in English or Spanish, in [Issues](https://github.com/rxberto/twinlock/issues) and [Discussions](https://github.com/rxberto/twinlock/discussions). [CONTRIBUTING.md](CONTRIBUTING.md) explains how to set up, test and propose a change in one page. Security problems go through [SECURITY.md](SECURITY.md), not public issues. The detailed plan is in [docs/plan](docs/plan/PLAN.md) (in Spanish).

Most of the code is written with [Claude Code](https://claude.com/claude-code). Before anything reaches `main` it has to pass CI on Ubuntu and macOS, CodeQL and an independent review against the phase's acceptance criteria; the maintainer steers the plan and reviews the result. The instructions it follows are in [CLAUDE.md](CLAUDE.md).

## License

[Apache 2.0](LICENSE). If you use Twinlock in research, [CITATION.cff](CITATION.cff) says how to cite it.
