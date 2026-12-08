"""Put TCP streams back together, keeping only the start of each direction.

Handles segments out of order, retransmissions and overlaps (first copy
wins), sequence numbers that wrap around 2^32, holes (the stream stops at the
first hole), captures that start mid-connection, and a 4-tuple reused by a new
connection. Only the first 64 KB of each direction is kept: every handshake
Twinlock reads fits in it with room to spare.
"""

from collections import OrderedDict
from collections.abc import Iterator
from dataclasses import dataclass, field

from twinlock.adapters.capture.packets import TCP_ACK, TCP_FIN, TCP_RST, TCP_SYN, Packet

KEEP = 64 * 1024
MAX_OPEN = 50_000  # open connections; beyond this the oldest is closed (a port scan, say)
MAX_SEGMENTS = 512  # per direction; enough for 64 KB in tiny segments
WRAP = 1 << 32


@dataclass(slots=True)
class Direction:
    isn: int | None = None  # sequence number of the SYN, if seen
    segments: list[tuple[int, bytes]] = field(default_factory=list)
    stored: int = 0
    fin: bool = False
    rst: bool = False
    acked: int = -1  # highest byte of the other side acknowledged, relative to its ISN

    def add(self, seq: int, payload: bytes) -> None:
        if not payload or len(self.segments) >= MAX_SEGMENTS or self.stored >= 2 * KEEP:
            return
        if self.isn is not None:
            rel = (seq - self.isn - 1) % WRAP
            if rel >= KEEP and rel < WRAP // 2:
                return  # beyond what we keep
        self.segments.append((seq, payload))
        self.stored += len(payload)

    def _base(self) -> int:
        if self.isn is not None:
            return (self.isn + 1) % WRAP
        # No SYN: start at the earliest segment, comparing modulo 2^32.
        first = self.segments[0][0]
        return min((s for s, _ in self.segments), key=lambda s: (s - first + WRAP // 2) % WRAP)

    def segments_before(self, end: int) -> int:
        """How many distinct segments carried bytes of the stream before `end`."""
        if not self.segments:
            return 0
        base = self._base()
        starts = {(s - base) % WRAP for s, _ in self.segments}
        return sum(1 for rel in starts if rel < end)

    def gave_up(self) -> bool:
        """This side sent data again, or closed: what a sender does when nothing comes back."""
        retransmitted = len({s for s, _ in self.segments}) < len(self.segments)
        return self.fin or self.rst or retransmitted

    def stream(self) -> tuple[bytes, bool]:
        """Contiguous bytes from the start, and whether a hole cut them short."""
        if not self.segments:
            return b"", False
        base = self._base()
        pieces = sorted(((s - base) % WRAP, d) for s, d in self.segments)
        out = bytearray()
        gap = False
        for rel, data in pieces:
            if rel > WRAP // 2:  # before the start: retransmitted SYN data or noise
                continue
            end = rel + len(data)
            if rel > len(out):
                gap = True
                break
            if end > len(out):
                out += data[len(out) - rel :]
            if len(out) >= KEEP:
                break
        return bytes(out[:KEEP]), gap


@dataclass(slots=True)
class Connection:
    a: tuple[str, int]  # first endpoint seen
    b: tuple[str, int]
    first_seen: float
    client: tuple[str, int] | None = None  # known once a SYN or SYN-ACK is seen
    dirs: dict[tuple[str, int], Direction] = field(default_factory=dict)
    closed: bool = False

    def direction(self, src: tuple[str, int]) -> Direction:
        d = self.dirs.get(src)
        if d is None:
            d = self.dirs[src] = Direction()
        return d

    def other(self, side: tuple[str, int]) -> tuple[str, int]:
        return self.b if side == self.a else self.a


FlowKey = tuple[tuple[str, int], tuple[str, int]]


def flow_key(p: Packet) -> FlowKey:
    x, y = (p.src, p.sport), (p.dst, p.dport)
    return (x, y) if x <= y else (y, x)


def _new_from_synack(conn: Connection, old: Direction | None, ack: int) -> bool:
    """A SYN-ACK on a known 4-tuple starts a new connection unless it fits the old one."""
    if conn.closed or any(d.fin for d in conn.dirs.values()):
        return True
    if conn.client is not None:
        client = conn.dirs.get(conn.client)
        if client is not None and client.isn is not None and (ack - 1) % WRAP != client.isn:
            return True  # it answers a different SYN
    if old is None:
        return False
    return old.isn is not None or bool(old.segments)


class Reassembler:
    """Feed TCP packets in capture order; collect finished connections."""

    def __init__(self) -> None:
        self.open: OrderedDict[FlowKey, Connection] = OrderedDict()

    def feed(self, p: Packet) -> Iterator[Connection]:
        key = flow_key(p)
        src = (p.src, p.sport)
        conn = self.open.get(key)
        is_syn = p.flags & TCP_SYN and not p.flags & TCP_ACK
        is_synack = p.flags & TCP_SYN and p.flags & TCP_ACK
        if conn is not None and (is_syn or is_synack):
            old = conn.dirs.get(src)
            if old is not None and old.isn == p.seq:
                pass  # the same SYN or SYN-ACK sent again
            elif is_syn or _new_from_synack(conn, old, p.ack):
                # The ports are being reused by a new connection.
                yield self.open.pop(key)
                conn = None
        if conn is None:
            if len(self.open) >= MAX_OPEN:
                yield self.open.popitem(last=False)[1]  # the oldest: memory stays bounded
            conn = Connection(a=src, b=(p.dst, p.dport), first_seen=p.timestamp)
            self.open[key] = conn
        d = conn.direction(src)
        if p.flags & TCP_SYN:
            d.isn = p.seq
            if not p.flags & TCP_ACK:
                conn.client = src
            elif conn.client is None:
                conn.client = (p.dst, p.dport)
                client = conn.direction(conn.client)
                if client.isn is None:  # the SYN was missed; its number is acked here
                    client.isn = (p.ack - 1) % WRAP
        d.add(p.seq + (1 if p.flags & TCP_SYN else 0), p.payload)
        if p.flags & TCP_ACK:
            other = conn.dirs.get(conn.other(src))
            if other is not None and other.isn is not None:
                rel = (p.ack - other.isn - 1) % WRAP
                if rel < WRAP // 2:
                    d.acked = max(d.acked, rel)
        if p.flags & TCP_FIN:
            d.fin = True
        if p.flags & TCP_RST:
            d.rst = True
        if p.flags & TCP_RST or (all(x.fin for x in conn.dirs.values()) and len(conn.dirs) == 2):
            conn.closed = True
            yield self.open.pop(key)  # done: free it now (a late ACK opens an empty one)

    def finish(self) -> Iterator[Connection]:
        yield from self.open.values()
        self.open = OrderedDict()
