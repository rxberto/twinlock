# Twinlock for organisations

What Twinlock gives an organisation that has to move to post-quantum cryptography, what a first week looks like, and an example. [Español](enterprise.es.md).

## The problem it solves

Security agencies ask organisations to move to post-quantum cryptography in the next few years, starting with an inventory. Two things make it hard: nobody knows where every connection's cryptography is decided, and the new keys and signatures are much larger, so links that are slow, lossy or watched by old equipment may stop working. Finding out in production means an outage.

Twinlock answers, from data that stays on your machines:

| Question | Answer | Who reads it |
|---|---|---|
| Where are we? | Each connection: post-quantum, classical (and who holds it back) or not known | Security team |
| What do we have? | A report with the fields of the Spanish post-quantum roadmap (CCN), and a CycloneDX CBOM | Auditors, management |
| What breaks if we change? | For every link, today's and tomorrow's handshake time, and whether it keeps working, gets slower or breaks | Network and operations |
| In what order? | Tasks in waves, servers first, the most urgent first, within your team's budget | Project lead |
| What changed this month? | The twin's history | Everyone |

## An example: the invented bank

The demo (`uvx twinlock demo`, or [online](https://rxberto.github.io/twinlock/)) is a bank with 201 machines, two months of captures and probes, offices, branches, and cash machines on fibre, 4G and satellite. Everything in it is made up; every figure below is what Twinlock gives for it, and you can check each one.

- **Inventory.** Of 505 connections, 202 need a new lock. Mail moved to post-quantum during November; payroll moved to TLS 1.3 but is still classical.
- **What to change first.** The cash machines' switch (`atm-switch.example`) goes first, priority 12.5: classical, used by cash machines on satellite, data that must stay secret for 10 years, and a server that refuses the hybrid key exchange. The arithmetic is shown, and every weight can be changed.
- **What breaks.** With ML-DSA-87 certificates, the full chain and client certificates, 458 of 504 links keep working, 7 break and 39 cannot be known yet. The 7 are cash machines on a narrowband satellite link: their handshake goes from 3.33 s to 10.95 s, and they give up after 10. `twinlock satellite` then works out, hour by hour, when they can connect and tries the cheapest fixes first: a shorter chain, session resumption, certificate compression.
- **Plan.** 45 tasks in 5 waves of at most 10.

## A first week

1. **Day 1. Install and look at the demo.** `pip install twinlock`, on a laptop or a server of your own. No account, no licence key, no outside connection.
2. **Days 1–2. Capture.** A few minutes to an hour of handshakes at two or three points (data centre egress, a branch, the cash machine network) with `tcpdump`. Only handshake metadata is used.
3. **Day 3. Describe.** An alias file naming your machines, networks and their links (fibre, 4G, satellite), and a list of your own servers for `twinlock probe`.
4. **Day 4. Read.** The report and the map, then the simulator with the changes you are considering.
5. **Day 5. Decide.** The plan in waves, with the reasons, for the people who will do the work.

## What to tell your CISO

The short version: nothing leaves your network, nothing on it is changed, and every number says where it comes from. The long version, question by question: [security and privacy](security/faq.md).

## What it does not do

It does not change configurations, certify compliance, read the contents of connections, or replace an expert's judgement. It does not capture live traffic yet. Its timing figures are modelled, checked against a lab for TLS over TCP. There has been no external security audit yet; for decisions that matter, plan one. The full list: [Limits](../README.md#limits).

## Licence and help

Apache 2.0: free to use, change and run inside your organisation, also commercially. Questions and pilot reports are welcome in [Discussions](https://github.com/rxberto/twinlock/discussions); vulnerabilities go privately through [SECURITY.md](../SECURITY.md).
