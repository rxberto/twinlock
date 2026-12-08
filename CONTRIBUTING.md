# Contributing to Twinlock

Thanks for helping. Issues and discussions are welcome in English or Spanish.

## Set up

You need `git`, `make` and `curl` on macOS or Linux.

```bash
git clone https://github.com/rxberto/twinlock.git
cd twinlock
make setup      # installs uv, the right Python and the dependencies into .venv
make demo       # prints the version
```

## Test

| Command | What it runs | When |
|---|---|---|
| `make check` | ruff (lint and format), mypy `--strict`, fast tests | before every commit; silent when green |
| `make fix` | ruff auto-fixes and formatting | when `make check` complains about style |
| `make test-all` | everything, slow and browser tests included (needs Node 22+) | before opening a pull request |
| `uv run pytest tests/test_cli.py -k version -q` | one test | while you work |

Mark tests that take more than a few seconds with `@pytest.mark.slow`.

## Propose a change

1. Open an issue first for anything bigger than a typo, so we can agree on the approach.
2. Branch from `main`, keep the change small, and write [Conventional Commits](https://www.conventionalcommits.org/) (`feat:`, `fix:`, `docs:`, `ci:`...).
3. Open a pull request using the template. CI must be green on Ubuntu and macOS.
4. Add a line to [CHANGELOG.md](CHANGELOG.md) under `Unreleased` if users will notice the change.

## Rules the code follows

- **Three states: `pq`, `classical`, `unknown`.** When in doubt, `unknown`. Calling an unseen connection safe is the worst bug this project can have.
- **We do not implement cryptography.** We read what others negotiate; maintained libraries do any decrypting or signing.
- **Test expectations come from outside**: another TLS stack (Go, OpenSSL) or `tshark`, never Twinlock's own output.
- **Every number says where it comes from**: `measured`, `modelled` or `assumed`.
- **Local by default.** No capture leaves the machine; no telemetry.
- **Metadata only.** No payloads, no key values.
- **Names from the network (SNI, certificates) are untrusted input.** Escape them in any interface and never pass them to an AI model as instructions.
- **Licences.** Twinlock is Apache 2.0. Check the licence of any new dependency (GPL ones such as Scapy cannot be used) and record why it was added in `docs/plan/DECISIONES.md`.

## Test data

Only synthetic captures under 200 KB, with `.example` domains and documentation IP ranges (192.0.2.0/24, 198.51.100.0/24, 203.0.113.0/24, 2001:db8::/32). Never a real capture.

The scenarios in `tests/scenarios/data` and the example in `examples/` are made by real handshakes in Go (`tools/fixtures`, see its README). To add a case, add it there and regenerate; never write the expected JSON by hand from Twinlock's output.

## Conduct and security

Everyone taking part follows the [Code of Conduct](CODE_OF_CONDUCT.md). Report security problems privately as described in [SECURITY.md](SECURITY.md).
