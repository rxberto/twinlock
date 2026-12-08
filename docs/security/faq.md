# Security and privacy: questions a security officer asks

Short answers first, then where to check each one. [Español](faq.es.md).

## What leaves my network?

**Nothing, unless you turn one of two things on.**

- Twinlock reads files you give it (captures, probe files, configuration) and writes only what you ask for (a report, a CBOM, the twin file). There is no telemetry, no update check and no account.
- The interface (`twinlock ui`, `twinlock demo`) is served from 127.0.0.1 and loads nothing from the internet: no fonts, scripts, images or analytics. A browser test counts every request the page makes and fails on any to another host.
- **`twinlock probe`** opens TLS connections, but only to the servers in a list you write. Without a list it does nothing.
- **The chat** (`twinlock ask`, `twinlock ui --chat`) sends your question and the tools' answers to Anthropic's API with your own account, after replacing every machine, address and name with a pseudonym. You can see exactly what will be sent before sending (`--preview`). It is off unless you start it, and it needs a separate install (`twinlock[agent]`).

Check it: [the threat model](threat-model.md), `web/e2e/fixtures.ts` (the request counter), [the agent](../agent.md).

## Does it decrypt our traffic or keep its contents?

**No.** It reads the start of each connection, the handshake, which travels in the clear: which key exchange each side offers and picks, and the protocol version. It never decrypts what the connection carries and never keeps packet contents, keys or random values. The one exception the standards require: QUIC hides its first packet with keys anyone can work out from the packet itself (RFC 9001), so Twinlock opens that packet to read the same handshake.

A test writes every report, CBOM, twin and JSON from captures and certificates whose keys and random values it knows, and searches the output for any piece of them, raw, as hex and as base64 (`tests/integration/test_no_key_material.py`).

## What is stored, and where?

One SQLite file (by default `twin.db` in the folder you run it from), readable by its owner only. It holds metadata: addresses, ports, server names, the key exchange and version seen, certificate facts (algorithm, key size, expiry) and when and in which file each was seen. You can open it with any SQLite tool, and deleting the file deletes everything. `twinlock demo` keeps its example bank in a temporary folder that is removed when it stops.

## Does it change anything on our network?

**No.** It proposes; it never changes a configuration. The AI tools it offers are read-only. The probe only performs handshakes and closes them, sending no application data.

## Who can reach the local interface?

It listens on 127.0.0.1 only, so other computers cannot. It refuses requests whose `Host` or `Origin` is not this machine, which stops web pages from reading it through your browser (DNS rebinding, cross-site requests). It has no login: **another program or user on the same computer can read the twin through it while it runs.** On a shared machine, run it only while you use it.

## How careful is the probe?

It contacts only the hosts in your list, refuses networks larger than a /24 (IPv4) or /120 (IPv6), makes at most one connection per second to each host and eight hosts at a time, gives every connection a time limit and reads at most 64 KB of an answer. `--dry-run` shows the plan without sending anything. Use it only on servers you own or have written permission to test.

## Can a hostile capture, file or server name attack us?

That is what most of the tests are about. Names from the network are written by strangers, so they are only ever shown as text and escaped (terminal, HTML, Markdown, the interface), and the AI only sees pseudonyms of them. The reader has bounded buffers and no recursion on input. Before 1.0, a fuzzer fed every way in (captures, probe files, every configuration file, the parsers, the local API) with broken inputs for an hour, and runs for 30 minutes every week; it found three crashes, all fixed, each with a test so it cannot come back; a last hour then found nothing in 788,000 inputs ([the record](fuzzing.md)). A 1 GB capture of nothing but handshakes (244,422 connections) was read in 18 seconds with 213 MB of memory on an Apple M5; the test allows 10 minutes and 1 GB.

Check it: [the threat model](threat-model.md) maps each threat to its defence and its test; `scripts/fuzz.py`.

## Can we trust the package itself?

- **No cryptography of its own.** Every algorithm comes from maintained libraries (OpenSSL through Python and `cryptography`). The cryptography Twinlock uses is listed in [its own CBOM](twinlock.cbom.json), and a test fails if the code uses something the list does not name.
- **Signed releases.** Each release's files are signed with Sigstore and carry their build provenance; PyPI receives them through Trusted Publishing (no password stored anywhere); the container image has its provenance and SBOM. [How to verify](../deploy.md#checking-a-release).
- **Dependencies.** Every release carries an SBOM; every change is checked for known vulnerabilities (pip-audit and npm audit) and every GitHub Action is pinned to a commit. Scores: [OpenSSF Scorecard](https://scorecard.dev/viewer/?uri=github.com/rxberto/twinlock).
- **Code.** CodeQL on every change, strict typing, and an independent review of each phase against its criteria. Report a vulnerability privately: [SECURITY.md](../../SECURITY.md).

## How sure is a verdict?

A connection is called post-quantum only after the server's answer has been seen; when anything is missing it says "not known", never "safe". Each kind of handshake is a test capture made by a real implementation (Go's `crypto/tls` and `x/crypto/ssh`, quic-go), cross-checked with Wireshark. Simulator figures are modelled and say so; each input says whether it was measured, worked out or assumed.

## Does it certify compliance?

**No.** The report follows the fields of the Spanish post-quantum roadmap (CCN) and the CBOM follows CycloneDX 1.6, but Twinlock certifies nothing, and every report says so. What it cannot know, such as what your data is worth, it leaves for you to fill in.

## What has not been checked?

- No external security audit yet. If you rely on Twinlock for decisions that matter, an independent audit is worth it, and we will gladly help one.
- The simulator's QUIC and DTLS parts have not been checked against a lab; only TLS over TCP has.
- The AI chat can be wrong even when every figure is right.

The full list: the Limits section of the [README](../../README.md#limits).
