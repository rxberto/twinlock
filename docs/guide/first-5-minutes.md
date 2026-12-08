# The first five minutes

From nothing to your own network on a map. macOS or Linux, Python 3.12 or newer. [Español](first-5-minutes.es.md).

## 1. Install (one minute)

```bash
pip install twinlock          # or, with uv: uv tool install twinlock
twinlock demo                 # optional: the example bank in your browser; Ctrl-C to stop
```

## 2. Capture a few minutes of traffic (two minutes)

Only on a network you own or have written permission to analyse. Twinlock reads files; capturing is done by `tcpdump` (built into macOS and most Linux) or Wireshark. Only the start of each connection matters, so the filter keeps the ports where post-quantum handshakes happen:

```bash
sudo tcpdump -i en0 -w my-network.pcap 'tcp port 443 or tcp port 22 or udp port 443'
```

`en0` is the usual Wi-Fi or Ethernet interface on a Mac; on Linux it is often `eth0` or `wlan0` (`tcpdump -D` lists them). Let it run while people work, then stop it with Ctrl-C. The file stays on your computer; Twinlock never sends it anywhere.

No capture at hand? Use the example: `examples/office.pcapng` in the [repository](https://github.com/rxberto/twinlock/tree/main/examples).

## 3. Read it (thirty seconds)

```bash
twinlock scan my-network.pcap
```

Each connection gets one line and a reason:

```text
STATE     SERVER                NAME                 KEY EXCHANGE
PQ        198.51.100.10:443     intranet.example     X25519MLKEM768
          TLS 1.3, server chose post-quantum
CLASSICAL 198.51.100.11:993     mail.example         x25519
          TLS 1.3, server refused post-quantum
CLASSICAL 198.51.100.12:443     payroll.example      x25519
          TLS 1.2, protocol too old for post-quantum
UNKNOWN   203.0.113.40:443      backup.example       -
          TLS, no server answer seen
```

- **PQ**: already post-quantum.
- **CLASSICAL**: not yet, and why: the server refused, the client never asked, or the protocol is too old. That tells you whom to call.
- **UNKNOWN**: not enough was seen to say. Twinlock never guesses "safe".

## 4. A report to share (thirty seconds)

```bash
twinlock report my-network.pcap -o report.html
```

One HTML file: the first page for whoever decides, then one card per service. It is in Spanish for now. For a standard inventory: `twinlock cbom my-network.pcap -o cbom.json`.

## 5. Remember it and see it (one minute)

```bash
twinlock twin import my-network.pcap
twinlock ui
```

The twin is one file, `twin.db`, in the folder you are in. `twinlock ui` opens the map in your browser, served from your own computer. Import new captures every week or month and the twin tells you what changed.

## Then

- What would break with the new certificates: `twinlock simulate --db twin.db --change hybrid-mldsa65`
- What to change first: `twinlock plan --db twin.db`
- The certificates a capture cannot show: list your servers and run `twinlock probe --targets my-servers.toml --dry-run`

Every command: [command by command](commands.md). What leaves your machine, and what does not: [security and privacy](../security/faq.md).
