# Show HN (draft)

**Title** (80 characters at most):

Show HN: Twinlock – find which connections break when you switch to post-quantum TLS

**URL:** https://github.com/rxberto/twinlock

**Text:**

Browsers and big servers now negotiate a post-quantum key exchange (X25519MLKEM768) by default, and the next step, post-quantum certificates, is much bigger: an ML-DSA-65 signature is 3,309 bytes against about 72 for ECDSA P-256. On fibre nobody notices. On a satellite link, an old cash machine or a middlebox that drops a ClientHello split across two packets, the connection may never start.

Twinlock is an open-source (Apache 2.0) tool that answers two questions before you change anything:

1. Which of my connections are already post-quantum, and who holds the rest back (the server refused, the client never asked, the protocol is too old)? It reads TLS, SSH and QUIC handshakes from a pcap, with its own reader, and asks only the servers you list.
2. What breaks if I turn on hybrid key exchange or ML-DSA certificates? It keeps a twin of the network on your machine and models every link (TCP slow start, loss, QUIC anti-amplification, how long each kind of client waits), checked against a lab of real Go TLS connections through netem: median error under 15% on 8 link profiles.

Try it without a capture: `uvx twinlock demo` opens an invented bank of 201 machines in your browser, served from 127.0.0.1. In it, cash machines on a narrowband satellite link go from 3.3 s to 11 s per handshake with ML-DSA-87 and a client certificate, and they give up after 10.

Things I care about and would like criticism on:

- It never calls a connection post-quantum without seeing the server's answer; with a half capture it says "unknown". The tests cut the server's packets out of every reference capture and check that nothing is judged.
- Nothing leaves your machine. No telemetry; the optional AI chat sends pseudonymised data only, and you can see it before it goes.
- It implements no cryptography; it reads what others negotiate.

Limits: it reads files, not live traffic; it does not model SSH timing yet; QUIC and DTLS parts of the model have not been checked against the lab; no external audit yet.

A comparison with Zeek and tshark on the same captures, with its caveats: https://github.com/rxberto/twinlock/blob/main/docs/comparison/README.md

Most of the code was written with Claude Code; every change passes CI on Ubuntu and macOS, CodeQL and a review against the phase's criteria, and I steer and review.
