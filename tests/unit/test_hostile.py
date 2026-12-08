"""Captures built to trick the reader: it must say unknown, or escape, never invent."""

from pathlib import Path

from support.hostile import (
    ACK,
    CLIENT,
    FIN,
    PSH,
    SERVER,
    SYN,
    client_hello,
    kexinit,
    server_hello,
    tcp,
    write_pcap,
)
from support.scenarios import cases

from twinlock.adapters.capture.files import Capture
from twinlock.adapters.capture.packets import decode
from twinlock.adapters.report import table
from twinlock.scan import scan

C, S = CLIENT, SERVER


def test_ssh_without_handshake_on_a_high_port_is_not_judged(tmp_path: Path) -> None:
    # The server listens on 60022 and the client uses 40000: guessing by port
    # would swap them and compute the negotiation backwards.
    client = b"SSH-2.0-client\r\n" + kexinit(["curve25519-sha256", "mlkem768x25519-sha256"])
    server = b"SSH-2.0-server\r\n" + kexinit(["mlkem768x25519-sha256", "curve25519-sha256"])
    path = write_pcap(tmp_path / "a.pcap", [
        tcp(S, C, 60022, 40000, 5000, 1000, PSH | ACK, server),
        tcp(C, S, 40000, 60022, 1000, 5000 + len(server), PSH | ACK, client),
    ])  # fmt: skip
    (r,) = scan(path).results
    assert (r.state, r.group) == ("unknown", None)


def test_ssh_client_order_decides(tmp_path: Path) -> None:
    client = b"SSH-2.0-client\r\n" + kexinit(["curve25519-sha256", "mlkem768x25519-sha256"])
    server = b"SSH-2.0-server\r\n" + kexinit(["mlkem768x25519-sha256", "curve25519-sha256"])
    path = write_pcap(tmp_path / "a2.pcap", [
        tcp(C, S, 40000, 60022, 999, 0, SYN),
        tcp(S, C, 60022, 40000, 4999, 1000, SYN | ACK),
        tcp(S, C, 60022, 40000, 5000, 1000, PSH | ACK, server),
        tcp(C, S, 40000, 60022, 1000, 5000 + len(server), PSH | ACK, client),
    ])  # fmt: skip
    (r,) = scan(path).results
    assert (r.server, r.port, r.group) == (S, 60022, "curve25519-sha256")
    assert (r.state, r.reason) == ("classical", "client")


def test_a_server_hello_from_one_side_alone_is_not_judged(tmp_path: Path) -> None:
    only = tcp(C, S, 40000, 443, 100, 1, PSH | ACK, server_hello(0x11EC))
    path = write_pcap(tmp_path / "c.pcap", [only])
    (r,) = scan(path).results
    assert (r.state, r.group) == ("unknown", None)


def test_a_group_the_client_never_offered_is_not_judged(tmp_path: Path) -> None:
    hello = client_hello(b"classic.example", groups=(0x1D,))
    path = write_pcap(tmp_path / "m.pcap", [
        tcp(C, S, 40000, 443, 100, 0, SYN),
        tcp(S, C, 443, 40000, 200, 101, SYN | ACK),
        tcp(C, S, 40000, 443, 101, 201, PSH | ACK, hello),
        tcp(S, C, 443, 40000, 201, 101 + len(hello), PSH | ACK, server_hello(0x11EC)),
    ])  # fmt: skip
    (r,) = scan(path).results
    assert (r.state, r.reason) == ("unknown", "invalid")


def test_reused_ports_seen_only_through_the_syn_ack(tmp_path: Path) -> None:
    first, second = client_hello(b"silent.example"), client_hello(b"other.example")
    path = write_pcap(tmp_path / "b.pcap", [
        tcp(C, S, 40000, 443, 100, 0, SYN),
        tcp(S, C, 443, 40000, 200, 101, SYN | ACK),
        tcp(C, S, 40000, 443, 101, 201, PSH | ACK, first),
        tcp(C, S, 40000, 443, 101 + len(first), 201, FIN | ACK),
        tcp(S, C, 443, 40000, 900000, 7000001, SYN | ACK),
        tcp(C, S, 40000, 443, 7000001, 900001, PSH | ACK, second),
        tcp(S, C, 443, 40000, 900001, 7000001 + len(second), PSH | ACK, server_hello(0x11EC)),
    ])  # fmt: skip
    silent, other = scan(path).results
    assert (silent.sni, silent.state) == ("silent.example", "unknown")
    assert (other.sni, other.state) == ("other.example", "pq")


def test_ssh_banner_is_escaped(tmp_path: Path) -> None:
    client = b"SSH-2.0-client\r\n" + kexinit(["mlkem768x25519-sha256"])
    server = b"SSH-2.0\x1b]0;PWNED\x07\x1b[2J\r-x\r\n" + kexinit(["mlkem768x25519-sha256"])
    path = write_pcap(tmp_path / "d.pcap", [
        tcp(C, S, 40000, 22, 999, 0, SYN),
        tcp(S, C, 22, 40000, 4999, 1000, SYN | ACK),
        tcp(S, C, 22, 40000, 5000, 1000, PSH | ACK, server),
        tcp(C, S, 40000, 22, 1000, 5000 + len(server), PSH | ACK, client),
    ])  # fmt: skip
    text = table(scan(path))
    assert not any(ord(ch) < 0x20 and ch != "\n" for ch in text)
    assert "\\x1b]0;PWNED" in text


def _keep(source: Path, out: Path, drop_from: set[str], drop_syn: bool) -> Path:
    frames = []
    linktype = 1
    for frame in Capture(source):
        linktype = frame.linktype
        p = decode(frame.linktype, frame.data, frame.timestamp)
        if p is not None and (p.src in drop_from or (drop_syn and p.flags & SYN)):
            continue
        frames.append(frame.data)
    return write_pcap(out, frames, linktype)


def test_nothing_judged_without_any_server_packet(tmp_path: Path) -> None:
    """Every packet from the servers removed, SYN-ACK included; then the SYN too."""
    for case in cases():
        if case["name"].startswith("noanswer_"):
            continue
        servers = {c["server"] for c in case["connections"]}
        for drop_syn in (False, True):
            out = tmp_path / f"{case['name']}_{drop_syn}.pcap"
            for r in scan(_keep(case["path"], out, servers, drop_syn)).results:
                assert (r.state, r.group) == ("unknown", None), (case["name"], drop_syn, r)


def test_a_share_the_client_never_sent_is_not_judged(tmp_path: Path) -> None:
    # RFC 8446 4.2.8: a group in supported_groups but without a key share needs a
    # HelloRetryRequest first; a ServerHello straight away must be rejected.
    hello = client_hello(b"a.example", groups=(0x1D, 0x11EC))  # share for x25519 only
    path = write_pcap(tmp_path / "k.pcap", [
        tcp(C, S, 40000, 443, 100, 0, SYN),
        tcp(S, C, 443, 40000, 200, 101, SYN | ACK),
        tcp(C, S, 40000, 443, 101, 201, PSH | ACK, hello),
        tcp(S, C, 443, 40000, 201, 101 + len(hello), PSH | ACK, server_hello(0x11EC)),
    ])  # fmt: skip
    (r,) = scan(path).results
    assert (r.state, r.reason) == ("unknown", "invalid")


def test_a_client_that_said_nothing_cannot_be_checked(tmp_path: Path) -> None:
    path = write_pcap(tmp_path / "h.pcap", [
        tcp(S, C, 443, 40000, 200, 101, SYN | ACK),
        tcp(S, C, 443, 40000, 201, 101, PSH | ACK, server_hello(0x11EC)),
    ])  # fmt: skip
    (r,) = scan(path).results
    assert (r.state, r.group) == ("unknown", None)


def test_grease_does_not_hide_a_post_quantum_only_offer() -> None:
    from twinlock.core.handshake import ClientHello, ServerFlight
    from twinlock.core.verdict import Result, judge_tls

    hello = ClientHello(groups=[0x2A2A, 0x11EC], key_shares=[0x11EC])
    base = Result("c", "s", 443, None, "tls", None, None, None, "unknown", "no_answer")
    r = judge_tls([hello], ServerFlight(alert=40), base, quic_v=None)
    assert (r.reason, r.hint) == ("failed", "pq_only")
