# Post-quantum and quantum: not the same thing

Two families of technology have "quantum" in their name. They answer the same worry in opposite ways, and Twinlock keeps them apart.

## The worry

A large enough quantum computer could break the public-key cryptography almost every connection uses today: RSA and elliptic curves (ECDH, ECDSA). None that can do it exists yet. But someone can record encrypted traffic now and decrypt it later ("harvest now, decrypt later"). So data that must stay secret for many years is already exposed.

**Mosca's inequality** puts it in one line. If data must stay secret for *x* years, migrating takes *y* years, and a quantum computer arrives in *z* years, the data is at risk when **x + y > z**.

`twinlock quantum risk` applies it to each kind of data you list in [`examples/quantum.toml`](../examples/quantum.toml). Nobody knows *z*, and Twinlock does not guess. It compares your years with published views, each with its source:

| Scenario | Years from 2026 | Source |
|---|---|---|
| `mosca-2015` | 5 (2031) | M. Mosca, IACR ePrint [2015/1075](https://eprint.iacr.org/2015/1075): "a 1/2 chance of breaking RSA-2048 by 2031" |
| `gri-2025-10y` | 10 | Global Risk Institute, [Quantum Threat Timeline Report 2025](https://globalriskinstitute.org/publication/quantum-threat-timeline-report-2025b/): "quite possible (28-49%) within the next 10 years" |
| `gri-2025-15y` | 15 | Same report: "likely (51-70%) in the next 15" |

Replace them with your own (a `[[scenario]]` table) if your risk committee has decided otherwise.

## Answer 1: post-quantum cryptography (PQC)

PQC is new mathematics that runs on ordinary computers and that quantum computers are not known to break. NIST standardised it in 2024:

- ML-KEM (FIPS 203) for exchanging keys;
- ML-DSA (FIPS 204) and SLH-DSA (FIPS 205) for signatures.

It is software. It goes through the same networks, inside the same protocols (TLS, SSH, IPsec), so the migration is a change of configuration and libraries. The cost is size: keys and signatures are much larger. That is why connections can get slower or break on slow links, small packets or old equipment. **Predicting where is what Twinlock is for.**

## Answer 2: quantum key distribution (QKD)

QKD is physics, not mathematics. Two devices send single photons over a dedicated fibre or from a satellite. Any eavesdropper disturbs them and can be noticed. Out of it comes a shared secret key.

It has hard limits:

- **Distance.** Photons get lost in fibre. With the system Ma, Qi, Zhao and Lo (2005) model, there is no key at all beyond about 142 km. Twinlock reproduces that limit and the paper's best photon number (`twinlock quantum qkd`). Longer links need **trusted nodes** in between, which hold the keys in the clear and must be guarded like a vault.
- **Rate.** A few kilobits per second over a metro fibre. From the Micius satellite, about 1.1 kbit/s during a night-time pass of a few minutes (Liao et al., *Nature* 549, 2017).
- **It does not authenticate.** QKD makes keys but cannot tell who is at the other end. That still needs classical or post-quantum signatures.
- **Dedicated hardware.** It needs its own fibres or ground stations, and the security of real devices depends on how they are built, not only on physics.

[`examples/qkd-metro.toml`](../examples/qkd-metro.toml) is a made-up metropolitan network, inspired by testbeds such as MadQCI: key rate per link, one hop too long, one satellite link. `twinlock quantum keyserver` runs a **simulated** key server with the ETSI GS QKD 014 interface on 127.0.0.1. It lets you try applications that will ask a QKD network for keys. It is not a quantum device, and its keys must never protect anything real.

## What security agencies say

National security agencies agree: **migrate to post-quantum cryptography first**. They have reservations about QKD:

- **United Kingdom, NCSC**, [*Quantum security technologies*](https://www.ncsc.gov.uk/whitepaper/quantum-security-technologies): "The NCSC will not support the use of QKD for government or military applications", and "QKD should not be solely relied upon for generating and distributing cryptographic keys."
- **France (ANSSI), Germany (BSI), the Netherlands (NLNCSA) and Sweden**, joint [*Position paper on quantum key distribution*](https://cyber.gouv.fr/en/publications/jointly-led-international-publications/position-paper-on-quantum-key-distribution/), January 2024: QKD "requires a dedicated communications infrastructure, it currently has significant functional limitations and is only suitable for niche use cases. Moreover, its security maturity is not yet sufficient." They recommend prioritising post-quantum cryptography.
- **United States, NSA**, [*Quantum Key Distribution (QKD) and Quantum Cryptography (QC)*](https://www.nsa.gov/Cybersecurity/Quantum-Key-Distribution-QKD-and-Quantum-Cryptography-QC/): does not recommend QKD for National Security Systems unless its limitations (authentication, special equipment, cost, insider risk at trusted nodes, denial of service) are overcome.

## In short

| | Post-quantum (PQC) | Quantum key distribution (QKD) |
|---|---|---|
| What it is | New mathematics, ordinary computers | Physics, single photons |
| Where it runs | Any network, existing protocols | Dedicated fibre or satellite links |
| Distance | Unlimited | About 100-150 km per hop over fibre |
| Authentication | Included (signatures) | Needs PQC or classical signatures anyway |
| Agencies | Recommended now | Niche, not a replacement |
| In Twinlock | Inventory, map, simulator | `twinlock quantum qkd`, simulated key server |
