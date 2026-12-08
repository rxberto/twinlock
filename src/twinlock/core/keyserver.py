"""A simulated QKD key server (KME) with the interface of ETSI GS QKD 014 V1.1.1.

For trying out applications that will ask a QKD network for keys, without
one. It is not a quantum device and not a secure key store: keys live in
memory, come from the source it is given (random bytes in the server), and
must never protect anything real.

Two servers made with `peer` share a pool of key: what one hands to its
application (enc_keys, the "master" side) the other hands to the peer
application by key ID (dec_keys, the "slave" side), once each. Field names
follow the standard's tables 9 (status), 11 (key container) and 13 (error).
"""

import base64
import uuid
from collections.abc import Callable
from dataclasses import dataclass, field

MAX_KEY_PER_REQUEST = 128
MIN_KEY_SIZE, MAX_KEY_SIZE, DEFAULT_KEY_SIZE = 64, 1024, 256


# What the server tells the application, by kind of error: fixed texts, so an
# answer never carries anything but these.
MESSAGES = {
    "peer": "no key is shared with that application",
    "number": f"number must be from 1 to {MAX_KEY_PER_REQUEST}",
    "size": f"size must be a multiple of 8 from {MIN_KEY_SIZE} to {MAX_KEY_SIZE} bits",
    "empty": "not enough key stored",
    "ids": f"ask for 1 to {MAX_KEY_PER_REQUEST} different key IDs",
    "unknown_id": "unknown or already used key ID",
}


class KeyServerError(ValueError):
    """An error the server answers with (HTTP 400 in the standard)."""

    def __init__(self, kind: str) -> None:
        super().__init__(MESSAGES[kind])
        self.kind = kind


@dataclass
class _Pool:
    source: Callable[[int], bytes]
    bits: int  # key still available
    capacity: int
    # key ID -> (the server that handed it out, the key), waiting for the other end
    given: dict[str, tuple[str, bytes]] = field(default_factory=dict)


@dataclass
class KeyServer:
    kme_id: str
    sae_id: str  # the application this server serves
    stored_bits: int
    source: Callable[[int], bytes] = field(repr=False)  # random bytes; never a default
    peer_kme: str = ""
    peer_sae: str = ""
    _pool: _Pool | None = field(default=None, repr=False)

    def __post_init__(self) -> None:
        if self._pool is None:
            self._pool = _Pool(self.source, self.stored_bits, self.stored_bits)

    def peer(self, kme_id: str, sae_id: str) -> "KeyServer":
        """The server at the other end, sharing the same pool of key."""
        self.peer_kme, self.peer_sae = kme_id, sae_id
        return KeyServer(kme_id, sae_id, self.stored_bits, self.source, self.kme_id, self.sae_id,
                         self._pool)  # fmt: skip

    @property
    def pool(self) -> _Pool:
        if self._pool is None:  # set in __post_init__
            raise RuntimeError("key server without a pool")
        return self._pool

    def _check_peer(self, sae: str) -> None:
        if sae != self.peer_sae:
            raise KeyServerError("peer")

    def status(self, slave_sae: str) -> dict[str, object]:
        self._check_peer(slave_sae)
        return {
            "source_KME_ID": self.kme_id,
            "target_KME_ID": self.peer_kme,
            "master_SAE_ID": self.sae_id,
            "slave_SAE_ID": slave_sae,
            "key_size": DEFAULT_KEY_SIZE,
            "stored_key_count": self.pool.bits // DEFAULT_KEY_SIZE,
            "max_key_count": self.pool.capacity // DEFAULT_KEY_SIZE,
            "max_key_per_request": MAX_KEY_PER_REQUEST,
            "max_key_size": MAX_KEY_SIZE,
            "min_key_size": MIN_KEY_SIZE,
            "max_SAE_ID_count": 0,
        }

    def enc_keys(
        self, slave_sae: str, number: int = 1, size: int = DEFAULT_KEY_SIZE
    ) -> dict[str, list[dict[str, str]]]:
        self._check_peer(slave_sae)
        if not 1 <= number <= MAX_KEY_PER_REQUEST:
            raise KeyServerError("number")
        if size % 8 or not MIN_KEY_SIZE <= size <= MAX_KEY_SIZE:
            raise KeyServerError("size")
        if number * size > self.pool.bits:
            raise KeyServerError("empty")
        keys = []
        for _ in range(number):
            key_id = str(uuid.uuid4())
            key = self.pool.source(size // 8)
            self.pool.bits -= size
            self.pool.given[key_id] = (self.kme_id, key)
            keys.append({"key_ID": key_id, "key": base64.b64encode(key).decode()})
        return {"keys": keys}

    def dec_keys(self, master_sae: str, key_ids: list[str]) -> dict[str, list[dict[str, str]]]:
        self._check_peer(master_sae)
        if not 1 <= len(key_ids) <= MAX_KEY_PER_REQUEST:
            raise KeyServerError("ids")
        if len(set(key_ids)) != len(key_ids):
            raise KeyServerError("ids")
        for k in key_ids:
            # Only the other end may collect a key: the server that gave it never does.
            if k not in self.pool.given or self.pool.given[k][0] == self.kme_id:
                raise KeyServerError("unknown_id")
        return {
            "keys": [
                {"key_ID": k, "key": base64.b64encode(self.pool.given.pop(k)[1]).decode()}
                for k in key_ids
            ]
        }
