"""What a handshake says, as plain facts: the input of every verdict.

The parsers in twinlock.adapters.protocols fill these in from the bytes on
the wire; twinlock.core.verdict decides from them. Nothing here reads files
or the network.
"""

from dataclasses import dataclass, field


@dataclass(slots=True)
class ClientHello:
    sni: str | None = None
    groups: list[int] = field(default_factory=list)  # supported_groups, in order
    key_shares: list[int] = field(default_factory=list)
    versions: list[int] = field(default_factory=list)
    session_id: bytes = b""
    ech: bool = False  # an outer ClientHello: the visible name is a cover
    size: int = 0  # bytes of the handshake message, header included


@dataclass(slots=True)
class ServerHello:
    version: int = 0
    cipher_suite: int = 0
    session_id: bytes = b""
    group: int | None = None  # key_share chosen by the server (TLS 1.3)
    psk: bool = False  # pre_shared_key accepted: resumption (TLS 1.3)
    retry: bool = False  # this is a HelloRetryRequest


@dataclass(slots=True)
class ServerFlight:
    hellos: list[ServerHello] = field(default_factory=list)
    curve: int | None = None  # TLS 1.2 ServerKeyExchange named curve
    certificate: bool = False
    change_cipher_spec_before_certificate: bool = False
    alert: int | None = None  # alert sent in the clear before any final ServerHello

    @property
    def final(self) -> ServerHello | None:
        """The ServerHello that settles the handshake (not a HelloRetryRequest)."""
        for h in self.hellos:
            if not h.retry:
                return h
        return None


@dataclass(frozen=True, slots=True)
class KexInit:
    version: str  # protocol version from the identification line, e.g. "2.0"
    kex: tuple[str, ...]
