# Twinlock, command by command

Every command, with what it shows. Commands assume Twinlock is installed (`pip install twinlock`); from a clone of the repository, put `uv run` in front. The example files are in [`examples/`](../../examples). [Español](commands.es.md).

## A report to show

```bash
twinlock report examples/office.pcapng examples/probe.json -o report.html
```

<p align="center"><img src="../assets/report-es.png" alt="First page of the example report, in Spanish: 8 services, 5 to change, 2 already post-quantum, and the five most urgent connections with what to do about each" width="700"></p>

One HTML file (or Markdown with `-o report.md`) that opens in any browser, reads well on a phone and prints cleanly. The first page is for whoever decides; then comes one card per service with the fields of the Spanish post-quantum roadmap (CCN). What Twinlock cannot know, such as what the data is worth, is left "por completar" (to be completed). It certifies nothing, and says so. The report is in Spanish only for now. For a standard inventory: `twinlock cbom ... -o cbom.json`.

## Ask your servers

What a capture cannot show (TLS 1.3 certificates travel encrypted) can be asked. List the servers that are yours in a file, like [`examples/targets.toml`](../../examples/targets.toml), and first look at what it would do:

```bash
twinlock probe --targets my-servers.toml --dry-run
twinlock probe --targets my-servers.toml --json > probes.json
```

<p align="center"><img src="../assets/probe-dry-run.svg" alt="twinlock probe --dry-run: the hosts it would contact and the five steps with each, without sending anything" width="700"></p>

Without a list it contacts nobody, it refuses networks larger than /24, and it goes slowly: at most one connection per second to each server.

## Remember the network

```bash
twinlock twin bench --db bank.db       # the example bank: 201 machines, two months
twinlock twin changes --db bank.db --from 2026-10-31 --to 2026-11-30
```

<p align="center"><img src="../assets/twin-changes.svg" alt="twinlock twin changes on the example bank between October and November 2026: 11 changes, among them a new branch, three cash machines that stopped being seen, mail moving to post-quantum and payroll moving to TLS 1.3" width="624"></p>

Import your captures and probe files every week or every month into one file on your machine, and ask it questions:

```bash
twinlock twin import my-network.pcap probes.json        # twice is harmless
twinlock twin changes --from 2026-10-31 --to 2026-11-30  # what changed
twinlock twin depends payroll.example                    # who would notice
twinlock twin priorities                                 # what to change first, and why
```

Each priority shows its arithmetic, and every number in it is a weight you can change in a file. What is not seen for 30 days stops counting, and comes back with its history if it returns.

## See it on a map

**[Open the demo](https://rxberto.github.io/twinlock/)**: an example bank of 201 machines, in your browser, with nothing to install. Or, on your machine:

```bash
twinlock demo                     # the example bank in your browser
twinlock ui --db twin.db      # your own twin
```

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="../assets/ui-map-dark.jpg">
    <img src="../assets/ui-map-light.jpg" alt="The map of the example bank: the headline says that of 505 connections, 202 need a new lock; on the left, groups of computers and cash machines by kind of link; on the right, each service with an open, closed or question-mark lock, joined by bands as wide as their connections" width="800">
  </picture>
</p>

The headline gives the answer first. On the left, who connects, grouped by kind of link; on the right, each service with its lock: closed (post-quantum), open (classical) or with a question mark (not known), most urgent first. Click a service to read, in plain words, what is going on, who holds it back and what to do; the technical detail is one click further. You can also drop a capture on the page to look at it, and view or download the report. It speaks Spanish or English, as your browser does, and works with the keyboard alone and on a phone, where the list comes before the map.

<p align="center">
  <img src="../assets/ui-sheet.jpg" alt="The sheet of atm-switch.example: an old lock; the server does not accept the new one; it is used by 40 cash machines on 4G and 17 on satellite; priority 12.5" width="520">
  <img src="../assets/ui-phone.jpg" alt="The same map on a phone, in Spanish: the headline, the filters and the list of services with their locks" width="200">
</p>

Nothing leaves your computer: the interface is served from 127.0.0.1, loads nothing from the internet, and a dropped capture is read and forgotten.

## What if I change it?

```bash
twinlock simulate --db twin.db --change hybrid-mldsa87-full --client-cert
twinlock simulate --profile geo --change hybrid-mldsa65   # one kind of link, with every input
```

<p align="center"><img src="../assets/simulate-demo.svg" alt="twinlock simulate on the example bank with ML-DSA-87 certificates, a long chain and client certificates: of 504 links, 458 work, 7 break and 39 are not known; the 7 that break are cash machines on a narrowband satellite link, whose connection would take 10.95 s when they wait 10" width="760"></p>

Pick a change (the hybrid key exchange, ML-DSA certificates, a long chain, client certificates) and Twinlock tells you, for every link of your network, how long a connection takes today and after the change, and whether it stays fine, gets slower or breaks, and why. In the example bank, the cash machines on a narrowband satellite link break: with the largest certificates, their connection would take 11 seconds and they give up after 10. Every figure is modelled, and every input says whether it was measured (with its source), worked out or assumed. When in doubt it says "not known": a protocol it cannot model yet (SSH), or a satellite link whose kind the alias file does not give, if the answer depends on it. The same answer is on the interface's "What if I change it?" page, which marks each group on the map.

<p align="center"><img src="../assets/ui-whatif.jpg" alt="The What if I change it page: of 504 connections, 458 stay fine, 0 get slower, 7 break and 39 are not known; a table with the cash machines on narrowband satellite breaking (3.33 s today, 10.95 s after, longer than the machine waits), SSH not modelled yet, cash machines on a satellite of unsaid kind not known, and every other link staying fine" width="760"></p>

The model was checked against a lab of real TLS connections (Go, X25519MLKEM768) through emulated links: across 8 link profiles and 4 changes, its median times are within 15% of the lab's ([the table](../simulator/calibration.md)).

## Satellites, hour by hour

```bash
twinlock satellite --aliases examples/aliases.toml --change hybrid-mldsa65   # or hybrid, hybrid-mldsa87-full
```

A low-orbit satellite is only overhead for a few minutes at a time, so a connection can only start while one is in view and must finish before it sets. Tell the alias file where a network is and which satellites it uses, and Twinlock works out, hour by hour, whether its machines still connect after the change, why, and the cheapest fix (a shorter chain, session resumption, certificate compression, keeping the connection open). It uses orbital data stored with Twinlock, so it works offline, and when that data is too old to trust it says "not known" instead of guessing. For a geostationary satellite it gives the distance and the round trip that distance alone sets.

<p align="center"><img src="../assets/ui-satellite.jpg" alt="The Satellites page: a geostationary satellite 38,088.7 km away with a 508.2 ms round trip from the distance alone; the remote cash machines on ORBCOMM, with orbits 1.3 days old and a 60 s wait; 23 hours work and 1 does not; a strip of 24 hours and a table giving, for each hour, the share of the hour a new connection gets through today and after, and why (a satellite stays in view up to 11 minutes and the handshake takes about 12 s; at 01:00 no satellite passes)" width="760"></p>

## Quantum risk and quantum keys

```bash
twinlock quantum risk      # which data would still be secret when a quantum computer could read it
twinlock quantum qkd       # how much key each link of a quantum key network makes
```

Post-quantum cryptography and quantum key distribution are different things; [this page](../quantum.md) explains both in plain words, and why security agencies recommend the first. `quantum risk` applies Mosca's inequality to the kinds of data you list, against published scenarios with their sources: Twinlock predicts no date. `quantum qkd` gives the key rate of each link of a made-up metropolitan network, with a model that reproduces a published result (the best photon number and the 142 km limit), and `quantum keyserver` runs a simulated key server with the ETSI GS QKD 014 interface on your machine, to try applications.

## What to change first

```bash
twinlock plan --db bank.db --budget 10      # tasks per wave; --json for machines
```

<p align="center"><img src="../assets/plan-demo.svg" alt="twinlock plan on the example bank: 45 tasks in 5 waves of at most 10; wave 1 turns on the hybrid key exchange in the servers that refuse it, highest priority first (atm-switch.example, tax-office.example, insurer.example, payroll.example), each with the reason it goes first" width="760"></p>

Twinlock splits the move to the hybrid post-quantum key exchange into waves, by rules and without any AI: servers first (a server that offers it breaks no one), then the clients that use them; links the simulator says would break are fixed first, and links it does not know about are checked first; the most urgent first; and no more tasks per wave than you say your team can do. Every task says why it is there and what it waits for. The same twin always gives the same plan.

## Ask in your own words

```bash
twinlock mcp --db bank.db                       # the twin's read-only tools, for any AI assistant
twinlock ask "What should I change first?" --db bank.db --preview   # see what would be sent
```

`twinlock mcp` lets an AI assistant on your machine (Claude Desktop, Claude Code and others) ask the twin through six read-only tools. `twinlock ask`, and the interface's "Ask" page with `twinlock ui --chat`, send your question to Claude with your own Anthropic account. Both are off until you use them. Before anything leaves, every machine, address and name is replaced by a pseudonym (`machine_3`, `address_5`), and you can see the question exactly as it will be sent; every conversation has a spending cap, each answer says what it cost, and any figure that did not come from Twinlock is flagged. [How it works](../agent.md).
