# Five easy issues (drafts)

To open on GitHub with the labels `good first issue` and `help wanted`. Each is small, has a clear test, and touches one part of the code. They come from the "Para después" list of `docs/plan/ESTADO.md`.

---

## 1. Probe every address of a name, not only the first

**Labels:** `good first issue`, `probe`

When a name in the targets file resolves to several addresses (DNS load balancing), `twinlock probe` asks only the first one, so a server behind the second address that refuses post-quantum is never seen. The README lists this as a limit.

**What to do:** in `src/twinlock/adapters/probe/run.py` and `network.py`, where names are resolved, expand a name into one endpoint per address (keeping the name as SNI), and keep the rate limit per address. The `--dry-run` output should list each address.

**Done when:** a test with a name resolving to two local addresses (see `tests/integration/test_probe_servers.py` for local servers) probes both, and the limit in the README goes away (both languages).

---

## 2. `twinlock twin` messages in Spanish

**Labels:** `good first issue`, `i18n`

The interface speaks Spanish and English, but the terminal output of `twinlock twin changes`, `depends` and `priorities` is English only.

**What to do:** follow how the interface chooses the language (`web/src/i18n.ts`) and add a `--lang es|en` option (default from `LANG`) to those three commands, with the strings in one table. Names that come from the network stay untouched.

**Done when:** `tests/unit/test_cli_twin.py` checks both languages for each command, and the README Limits line is updated in both languages.

---

## 3. Read QUIC's CONNECTION_CLOSE in Initial packets

**Labels:** `good first issue`, `sensor`

A QUIC handshake that fails shows as "no answer", because the alert travels in a CONNECTION_CLOSE frame that Twinlock does not read yet. TLS over TCP already reports `failed` with the alert's name.

**What to do:** in the QUIC reader (`src/twinlock/adapters/protocols/quic.py`), after decrypting an Initial packet, read CONNECTION_CLOSE frames (type 0x1c, RFC 9000 §19.19) and map a TLS alert (error codes 0x0100–0x01ff, RFC 9001 §4.8) to the existing `alert` field.

**Done when:** a new scenario made with quic-go in `tools/fixtures` (a server that only accepts a group the client does not offer) gives `unknown` + `failed` with the alert, cross-checked with tshark like the other scenarios.

---

## 4. A link profile for low-orbit broadband satellite

**Labels:** `good first issue`, `simulator`

`examples/links.toml` has ten link profiles, from Ethernet to narrowband satellite, each with its sources. Low-orbit broadband constellations (round trips of tens of milliseconds, frequent handovers) are missing.

**What to do:** in `src/twinlock/core/links.py` (whose defaults `examples/links.toml` shows), add a `leo_broadband` profile with published round-trip, bandwidth and loss figures, each with its source, and mark every assumed value as such (see how the other profiles do it).

**Done when:** `tests/unit/test_simulate.py` passes with the new profile, `twinlock simulate --profile leo_broadband --change hybrid-mldsa65` runs, and `docs/research/sources.md` lists the sources.

---

## 5. Shell completion for the command line

**Labels:** `good first issue`, `cli`

`twinlock` has many commands and options; tab completion would help.

**What to do:** add `twinlock completion bash|zsh|fish`, which prints a completion script generated from the argparse parser in `src/twinlock/cli.py`. Prefer no new dependency; if one is needed, check its licence first and record why in `docs/plan/DECISIONES.md`.

**Done when:** a test checks that every command and option of the parser appears in each script, and `docs/guide/commands.md` (and its Spanish twin) say how to install it.
