# Threat model

Twinlock reads captures of other people's traffic and, from version 0.3, will talk to hosts a user lists. This page says what can go wrong and what stops it. Report problems as explained in [SECURITY.md](../../SECURITY.md).

## What we protect

1. **The truth of a verdict.** Calling a connection post-quantum when it is not is the worst possible failure: a company would stop worrying about it.
2. **The user's data.** Captures can hold secrets. They must never leave the machine or be copied anywhere.
3. **The user's terminal, browser and, later, AI model**, from text written by strangers.
4. **Hosts nobody asked us to touch.**

## Threats and defences

| Threat | Defence | Checked by |
|---|---|---|
| A capture with only part of a conversation makes a classical connection look post-quantum | A verdict needs the server's answer and, without the TCP handshake, both sides heard; a server that picks a group the client never offered is `unknown` | `tests/scenarios/test_never_lies.py`, `tests/unit/test_hostile.py` (every server packet removed, then the SYN too) |
| Reused ports or missing SYNs glue two connections together | A new SYN, or a SYN-ACK that answers a different SYN or comes after a close, starts a new connection | `tcp_port_reuse`, `tcp_reuse_without_syn`, `tcp_synack_other_syn` scenarios |
| A hint blames packet size when the offer did arrive | `large_hello` only when the server sent nothing, never acknowledged the end of the ClientHello, and the client retried or gave up | `tls_large_hello_dropped`, `tls_no_answer`, `capture_truncated` scenarios |
| A crafted capture crashes, hangs or exhausts the reader | Bounded buffers (64 KB per direction, 512 segments, 16 MB blocks, 50,000 open connections), no recursion on input, fuzzing with 700 damaged and random files and a time limit | `tests/unit/test_fuzz.py`, `tests/integration/test_performance.py` (100 MB of handshakes, and 100 MB of unanswered SYNs) |
| A server name, certificate field or SSH banner carries terminal escape codes or instructions | Everything from the network is escaped to printable ASCII in the table and in JSON; it will never be given to an AI model as instructions | `tls_sni_control_chars` scenario, `test_ssh_banner_is_escaped` |
| Packet contents or keys end up on disk | Only handshake metadata is kept; nothing is written except what the user asks for | Phase 3 adds a test that searches every output for key material |
| Data leaves the machine | No network code in the scanner, no telemetry | Code review; phase 3 probes only reach listed hosts |
| A probe touches a host outside the user's list | No list, no probe; ranges larger than /24 refused; one connection per second per host; `--dry-run` | Phase 3 acceptance tests |
| A compromised dependency or CI step | Few dependencies (only `cryptography` at run time), locked with hashes; actions pinned by commit; read-only CI token; CodeQL, zizmor and OpenSSF Scorecard | `.github/workflows` |

## Out of scope

Breaking encryption, reading application data, and attacks that need the user to run Twinlock against networks they have no permission to analyse.
