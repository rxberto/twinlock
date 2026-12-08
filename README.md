<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/assets/banner-dark.svg">
    <img src="docs/assets/banner-light.svg" alt="Twinlock: test the switch on a copy of your network" width="100%">
  </picture>
</p>

<p align="center">
  <a href="LICENSE"><img alt="License: Apache 2.0" src="https://img.shields.io/badge/license-Apache%202.0-blue"></a>
  <img alt="Status: early development" src="https://img.shields.io/badge/status-early%20development-orange">
</p>

**Twinlock builds a digital twin of your network and tells you which connections will break when you switch to post-quantum cryptography, before you switch.**

> [!NOTE]
> Early development: there is nothing to install yet. Watch the repository to hear about the first release.

## Why

Quantum computers will be able to break most of the public-key cryptography that networks rely on today, so every organisation has to replace it. Two things make that hard:

- **Nobody knows where it all is.** Inventory tools read configuration files. What a connection actually uses depends on what both ends agree on.
- **The replacement is much bigger.** A post-quantum ML-DSA-65 signature takes 3,309 bytes; the ECDSA signature it replaces takes about 70. On fibre you will not notice. On a satellite link or an old cash machine, the connection may never come up.

## How it works

```mermaid
flowchart LR
  A["Watch<br/>what each connection<br/>really negotiates"] --> B["Copy<br/>the network into<br/>a digital twin"]
  B --> C["Switch<br/>the cryptography<br/>in the copy"]
  C --> D["Plan<br/>what to change first<br/>and what would break"]
```

1. **Watch.** Reads network captures and records which cryptography each pair of machines agreed on, and which side is holding the change back.
2. **Copy.** Keeps a model of the network: machines, links and what depends on what.
3. **Switch.** Simulates the change on every link, from fibre to satellite.
4. **Plan.** Proposes an order for the migration and explains it.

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
| 0.1.0 | Foundations | Planned |
| 0.2.0 | Sensor | Planned |
| 0.3.0 | Inventory | Planned |
| 0.4.0 | Twin | Planned |
| 0.5.0 | Interface | Planned |
| 0.6.0 | Simulator | Planned |
| 0.7.0 | Satellites and quantum | Planned |
| 0.8.0 | Learning and agent | Planned |
| 1.0.0 | Launch | Planned |
<!-- status:end -->

## Contributing

Ideas, questions and bug reports are welcome in [Issues](../../issues). The detailed plan is in [docs/plan](docs/plan/PLAN.md) (in Spanish).

Most of the code is written with [Claude Code](https://claude.com/claude-code) and approved by a person before it is merged. The instructions it follows are in [CLAUDE.md](CLAUDE.md).

## License

[Apache 2.0](LICENSE)
