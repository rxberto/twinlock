# Fixture generator

Makes the synthetic captures in `tests/fixtures/sensor`. Each connection is a
real handshake by another implementation, over local sockets:

| Protocol | Library |
|---|---|
| TLS 1.2 and 1.3, ECH | Go 1.26 `crypto/tls` |
| SSH | `golang.org/x/crypto/ssh` |
| QUIC v1 | `github.com/quic-go/quic-go` |

The bytes each side sent are wrapped in Ethernet/IPv4/IPv6/TCP/UDP packets
with documentation addresses and `.example` names, and written as pcap or
pcapng with different link types, byte orders and timestamp units. Transport
trouble (reordering, retransmissions, holes, sequence wraparound, mid-stream
starts, cut-off files) is added on purpose.

Next to each capture goes a JSON file with the expected result. It is derived
from how the connection was configured and from Go's own
`tls.ConnectionState` (negotiated group, version, HelloRetryRequest,
resumption, ECH), never from Twinlock. Every capture with server answers also
gets a `noanswer_*` copy without them.

Regenerate (needs Go 1.25 or newer; it fetches the right toolchain):

```bash
cd tools/fixtures
go run . -out ../../tests/fixtures/sensor
```

Handshake bytes are random on every run, so all captures change; the expected
results do not.
