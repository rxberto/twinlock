# The simulator

`twinlock simulate` and the interface's "What if I change it?" page answer one question: **what breaks if the cryptography changes?** For every link of the twin, they work out how long a connection takes today and after the change, and whether it stays fine, gets slower or breaks.

Every figure the simulator gives is **modelled**. Every input it uses says whether it was **measured** (a published measurement, cited), **modelled** (worked out) or **assumed** (no source found; chosen and said so). The inputs live in a file you can replace: [`examples/links.toml`](../../examples/links.toml), passed with `--links`.

## The changes

| Change | What it adds | Source |
|---|---|---|
| `hybrid` | X25519MLKEM768 key exchange: 1,184-byte ML-KEM-768 key plus X25519 from the client, 1,088-byte ciphertext plus X25519 from the server | FIPS 203; draft-ietf-tls-ecdhe-mlkem |
| `hybrid-mldsa44` | ML-DSA-44 certificates: 1,312-byte keys, 2,420-byte signatures | FIPS 204, table 2 |
| `hybrid-mldsa65` | ML-DSA-65: 1,952-byte keys, 3,309-byte signatures | FIPS 204, table 2 |
| `hybrid-mldsa87-full` | ML-DSA-87 (2,592 and 4,627 bytes) and a chain of two intermediates | FIPS 204, table 2 |
| `--client-cert` | the client also sends a certificate and a signature | RFC 8446 |
| `--split-hellos-dropped` | something on the path drops a ClientHello that needs two packets | known middlebox behaviour |

Today's connection, the one every change is compared with, is X25519 with ECDSA P-256 certificates and one intermediate.

## The model

The model is a formula, not a packet simulator, so the 200 machines of the example bank take well under a second. Links that behave alike (same kind of link, kind of machine and transport) are worked out once.

For TLS 1.3 over TCP, the time until the first answer is:

- the TCP handshake (one round trip);
- the ClientHello going up;
- the server's flight coming down, in slow-start rounds: the first window holds 10 segments (RFC 6928) and every further round waits one round trip. This is where large post-quantum certificates usually cost time;
- the client's Finished and request going up, and the answer coming down (one round trip);
- the time to put every byte on the link at its speed;
- losses: a lost segment costs one round trip when later segments reveal it, a tail loss probe when it is the last one, and the retransmission timer (1 s for a lost SYN, RFC 6298; at least 200 ms otherwise, as in Linux) when it is lost again.

Over UDP (QUIC, DTLS 1.3), a lost datagram waits for the probe timer, about 1 s (RFC 9002 section 6.2.2; RFC 9147 section 5.8.2). Before the client answers, a QUIC server may send at most three times what it received (RFC 9000 section 8.1), so large certificates cost a round trip. QUIC needs datagrams of 1,200 bytes (RFC 9000 section 14): a link that cannot carry them breaks it. DTLS has neither rule. The UDP part of the model has not been checked in the lab yet: only TLS over TCP has.

Randomness comes from one seed. Each packet gets its own random draw, and the number of times it is lost grows with the loss rate for that same draw. So **more loss or less speed can never give a better result**, and the same seed always gives the same result. Property tests check both (`tests/unit/test_simulate.py`).

### Verdicts

- **Breaks**: after the change it fails in 5% of attempts or more (even if it already failed today), or the change needs something the link cannot do (split hellos dropped, QUIC on a small MTU). An attempt fails when it takes longer than the machine waits (30 s by default, 10 s for cash machines) less a margin for the model's own error: the largest exam error, 15%. So a link the model puts at 9 s, for a machine that waits 10 s, already counts as breaking.
- **Slower**: the median grows by 50% or more.
- **Works**: anything less.
- **Not known**: the kind of link is not declared, or the protocol is not modelled yet (SSH, for now), or a `satellite` link of unsaid kind gives different answers as geostationary and as narrowband satellite (both are tried). Never "works" by default.

Every threshold is an assumption, in the `[verdict]` and `[timeout_s]` sections of the links file.

## The lab

[`tools/lab`](../../tools/lab) makes real TLS 1.3 connections with Go's `crypto/tls` (X25519MLKEM768 included) between two Docker containers. Linux netem slows each container's outgoing traffic: the client's side is the uplink and the server's side the downlink. It sets the delay (half the round trip on each side), the speed and the loss; the MTU is set on the interface. `scripts/lab.py` runs it and saves `lab.json`.

Go has no ML-DSA yet. ML-DSA certificates are therefore ECDSA certificates padded with a private extension to the size an ML-DSA certificate and signature would have. Over a slow link, what costs time is the bytes, not the microseconds spent signing. The CPU cost of ML-DSA is not measured here (decision 50).

Two sets of measurements are kept apart:

- **calibration**: four made-up links. They are the only data that may be used to fit the model's two constants (a fixed overhead and a factor on the link speed). A fit was tried and made the exam worse, so the constants chosen before the lab are kept (decision 54);
- **exam**: the eight link profiles Twinlock ships, each with four changes. They are never used to fit anything. The acceptance is a median error of at most 15% on every one.

The comparison is in [calibration.md](calibration.md), written by `scripts/lab_compare.py`. The CI's "simulator lab" job runs the lab again on two profiles, ADSL and GEO. Fibre was left out of it after a rerun with few connections put it at 15.9%: that choice was made after seeing the result, so it is a choice about the CI check, not about the acceptance, which the recorded exam covers (decision 55). On a machine without Docker, those tests show as skipped.

To run it yourself (Docker, about 30 minutes):

```sh
uv run python scripts/lab.py            # writes docs/simulator/lab.json
uv run python scripts/lab_compare.py    # writes docs/simulator/calibration.md
```

## Sources of the link profiles

The numbers are in `examples/links.toml`, each with its origin. Mobile and satellite figures are medians from crowdsourced tests: guidance, not guarantees. Every loss rate is an assumption: no source gives a typical one.

- R1. IEEE 802.3, 1000BASE-T (clause 40).
- R2. RFC 894, IP over Ethernet. https://www.rfc-editor.org/rfc/rfc894
- R3. FCC, *Thirteenth Measuring Broadband America Fixed Broadband Report*, 2023. https://data.fcc.gov/download/measuring-broadband-america/2023/2023-Fixed-Measuring-Broadband-America-Report.pdf
- R4. Ookla Speedtest Global Index, 2025 figures, as reported by ISPreview, December 2025. https://www.ispreview.co.uk/index.php/2025/12/2025-vs-2024-uk-broadband-and-mobile-speeds-vs-the-world.html
- R5. ITU-T G.992.5 (ADSL2+). https://www.itu.int/rec/T-REC-G.992.5
- R6. Ookla analysis of Wi-Fi download speeds, via FoneArena, 2025. https://www.fonearena.com/blog/468910/apple-n1-wi-fi-chip-download-speed-vs-android-flagship-ookla.html
- R7. Opensignal, *State of the Mobile Network Experience*, 2019. https://insights.opensignal.com/reports/2019/05/global-state-of-the-mobile-network
- R8. Ookla, *US Connectivity Report H2 2025*, via RCR Wireless, 2026. https://www.rcrwireless.com/20260203/5g/ookla
- R9. Opensignal, Europe 5G study Q1 2026, via ISPreview. https://www.ispreview.co.uk/index.php/2026/06/opensignal-q1-2026-study-ranks-uk-bottom-for-5g-mobile-performance-in-europe.html
- R10. Opensignal, *Sweden Mobile Network Experience*, December 2025. https://insights.opensignal.com/reports/2025/12/sweden/mobile-network-experience
- R11. Ookla Q1 2025 satellite analysis, via IEEE ComSoc Techblog, 2025. https://techblog.comsoc.org/2025/07/18/geo-satellite-internet-from-hughesnet-and-viasat-cant-compete-with-leo-starlink-in-speed-or-latency/
- R12. Starlink, *Network Update*, 2025. https://starlink.com/updates/network-update
- R13. Ookla H2 2025 Starlink figures, via Broadband Breakfast, 2026. https://broadbandbreakfast.com/starlink-speeds-improved-in-second-half-of-2025-ookla/
- R14. IFIP Networking 2025, Starlink latency and loss. https://dl.ifip.org/db/conf/networking/networking2025/1571125226.pdf
- R15. *Mobile Satellite Internet*, RIPE 71, 2015. https://ripe71.ripe.net/presentations/15-Presentation-Mobile-Satellite-Internet.pdf
- R16. Iridium, *Iridium Certus 100*. https://www.iridium.com/services/iridium-certus-100
- R17. *Architecture of ORBCOMM Little LEO global satellite system for mobile and personal communications*, Microwave Journal: subscriber downlink 4,800 bit/s, uplink 2,400 bit/s. https://microwavejournal.com/articles/39512-architecture-of-orbcomm-little-leo-global-satellite-system-for-mobile-and-personal-communications

The physics minimum for a geostationary round trip is 4 × 35,786 km ÷ 299,792 km/s = 477 ms. Measured medians (R11) are about 680 ms.

Protocol constants: RFC 6928 (initial window), RFC 6298 (retransmission timer), Linux `include/net/tcp.h` (`TCP_INIT_CWND`, `TCP_TIMEOUT_INIT`, `TCP_RTO_MIN`), RFC 9000 and RFC 9002 (QUIC), RFC 9147 (DTLS 1.3), RFC 8446 (TLS 1.3).

## What it does not do

- It tends to give 10–14% less time than the lab on links under 50 ms of round trip (largest exam error 14.3%, mean 9.2%). Verdicts compare the change with today in the same model, so this bias affects them little.
- It does not model the CPU time of ML-DSA signatures or ML-KEM, which is small next to a slow link but not zero on a small device.
- It does not model SSH, IKE or other protocols yet: they show as "not known".
- It does not use the sensor's `large_hello` hint: a link where a split ClientHello was seen dropped is only treated as such with `--split-hellos-dropped`.
- Verdicts compare the change with today. With more loss, today gets slower too, so a link can move from "slower" back to "works" even though both times grew (times and failures never improve; the property tests check those).
- Orbits are modelled only by `twinlock satellite` (see [satellites.md](satellites.md)); `simulate` uses each profile's median round trip. It does not model congestion from other traffic or links whose speed changes over time.
- It does not deduce the kind of link from the traffic: the alias file says it.
