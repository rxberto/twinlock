# Threat model

Twinlock reads captures of other people's traffic and, from version 0.3, talks to hosts a user lists. This page says what can go wrong and what stops it. Report problems as explained in [SECURITY.md](../../SECURITY.md).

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
| A server name, certificate field or SSH banner carries terminal escape codes or instructions | Everything from the network is reduced to printable ASCII, then escaped for HTML or Markdown in reports; it will never be given to an AI model as instructions | `tls_sni_control_chars` scenario, `test_ssh_banner_is_escaped`, `tests/unit/test_inventory_report.py` |
| A name in a report runs a script or loads something from the internet | The HTML report has no scripts or external resources, and a Content-Security-Policy (`default-src 'none'`) forbids them; Markdown escapes every character that could start a tag or a link | `test_html_is_self_contained_and_inert`, `test_markdown_escapes_hostile_names` |
| Packet contents or keys end up on disk | Only handshake and certificate metadata is kept; nothing is written except what the user asks for; reports are created readable by their owner only | `tests/integration/test_no_key_material.py` searches every output for every random-looking piece of its capture (raw, hex, base64); `test_no_output_contains_the_certificates` does the same with the test servers' certificates |
| Data leaves the machine | No network code in the scanner or the report, no telemetry | Code review; probes only reach listed hosts |
| A probe touches a host outside the user's list | No list, no probe; networks larger than /24 (IPv4) or /120 (IPv6) refused; `--only` must name a listed host; one connection per second per host, eight hosts at a time; `--dry-run` | `tests/unit/test_targets.py`, `tests/unit/test_cli_probe.py`, `tests/unit/test_probe_rules.py` |
| A hostile server hangs the probe or sends a huge answer | Every connection has a time limit; at most 64 KB of an answer is read; a malformed answer is `unknown` | `tests/integration/test_probe_servers.py` (a server that never answers) |
| A probe file edited by hand makes the report lie or crash | Probe files are checked against the values the rest of Twinlock knows and refused otherwise | `tests/unit/test_probe_file.py` |
| A compromised dependency or CI step | Few dependencies at run time (`cryptography`, `cyclonedx-python-lib` and its five small permissive dependencies), locked with hashes; actions pinned by commit; read-only CI token; CodeQL, zizmor and OpenSSF Scorecard | `.github/workflows` |

## Out of scope

Breaking encryption, reading application data, and attacks that need the user to run Twinlock against networks they have no permission to analyse.
