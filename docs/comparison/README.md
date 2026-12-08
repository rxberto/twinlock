# Twinlock, Zeek and tshark on the same captures

A comparison you can run again with one command (`make compare`, needs Docker). [Español](README.es.md). The full table: [results.md](results.md).

## Read this first

- **The captures are Twinlock's own test set.** They were made to test Twinlock, and every corner where it was once wrong was added to them, so Twinlock getting every one right says it passes its own tests, not that it is better everywhere. Bring captures of your own: the script reads any folder of scenarios in the same format.
- **Zeek and tshark are not post-quantum tools.** They read handshakes, very well; they do not give a verdict. To compare, one rule, the same for both and written in [`scripts/compare.py`](../../scripts/compare.py), turns what they log into one: the group the server chose is post-quantum or not; a server that answered with TLS 1.2 or older is classical; anything else is unknown. A person reading their output could do better than the rule in some cases.
- **They do much that Twinlock does not**: Zeek watches live traffic at scale and logs dozens of protocols; tshark decodes nearly every protocol there is. Twinlock only reads files.

## The captures

74 captures made by real implementations (Go's `crypto/tls` and `x/crypto/ssh`, quic-go), each with the answer it must get written next to it from how the connection was configured, never from any of the three tools. 40 are complete conversations (45 connections): TLS 1.2 and 1.3, HelloRetryRequest, resumption, ECH, failed handshakes, SSH, QUIC, eight link layers, TCP out of order, duplicated, wrapped and reused. The other 34 (46 connections) are the same conversations with the server's packets or the start cut out: what a capture taken in the wrong place looks like, where the only right answer is "unknown".

## Results

| Tool | Right, complete | Right, cut | Said post-quantum when it was not |
|---|---|---|---|
| Twinlock 1.0.0 | 45 of 45 | 46 of 46 | 0 |
| Zeek 9.0.2 | 41 of 45 | 46 of 46 | 0 |
| tshark 4.4.19 | 37 of 45 | 46 of 46 | 1 |

What the differences are:

- **All three read the key exchange right whenever they decoded the handshake.** Every group name Zeek and tshark logged matches the expected one, post-quantum ones included (`X25519MLKEM768`, `SecP256r1MLKEM768`, `mlkem768x25519-sha256`).
- **None of them calls a cut capture post-quantum.** On the 34 captures with the server's answer or the start missing, all three end up at "unknown".
- **Zeek** logs nothing for OpenBSD's loopback link type or for a capture that starts at the server's answer, and twice misses the second of two connections on the same ports whose opening is only half captured. It says nothing rather than something wrong: 4 "unknown" where the answer could be known.
- **tshark** has no field for the key exchange an SSH server chose (it shows both lists, and choosing is left to the reader), so the rule gives "unknown" for the 4 SSH captures. With two connections on the same ports whose opening is half captured it sees one stream, so the rule gives the first connection the second's answer: once that is "post-quantum" for a connection that never got an answer, and once "classical". This is the mistake Twinlock is built to avoid; a person reading tshark's packets could catch it.

## What the comparison does not cover

- What only Twinlock does, which has nothing to compare against here: who holds each connection back, asking servers (`twinlock probe`), the twin, the simulator and the plan.
- Live traffic and very large captures, where Zeek is built to shine.
- Asking servers, compared with tools such as testssl.sh or sslyze. That needs servers with known configurations in containers, and is left for later.

## Run it again

```bash
make compare
```

It runs Zeek's official image and a tshark image built from Debian, both pinned by digest, with no network, on `tests/scenarios/data`, and writes [results.md](results.md).
