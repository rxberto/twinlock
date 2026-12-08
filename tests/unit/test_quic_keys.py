"""QUIC Initial keys against the published test vectors (RFC 9001 A.1, RFC 9369 A.1)."""

import pytest

from twinlock.adapters.protocols.quic import VERSION_1, VERSION_2, initial_keys

DCID = bytes.fromhex("8394c8f03e515708")


@pytest.mark.parametrize(
    ("version", "server", "key", "iv", "hp"),
    [
        (VERSION_1, False, "1f369613dd76d5467730efcbe3b1a22d", "fa044b2f42a3fd3b46fb255c",
         "9f50449e04a0e810283a1e9933adedd2"),
        (VERSION_1, True, "cf3a5331653c364c88f0f379b6067e37", "0ac1493ca1905853b0bba03e",
         "c206b8d9b9f0f37644430b490eeaa314"),
        (VERSION_2, False, "8b1a0bc121284290a29e0971b5cd045d", "91f73e2351d8fa91660e909f",
         "45b95e15235d6f45a6b19cbcb0294ba9"),
        (VERSION_2, True, "82db637861d55e1d011f19ea71d5d2a7", "dd13c276499c0249d3310652",
         "edf6d05c83121201b436e16877593c3a"),
    ],
)  # fmt: skip
def test_initial_keys(version: int, server: bool, key: str, iv: str, hp: str) -> None:
    keys = initial_keys(version, DCID, server=server)
    assert (keys.key.hex(), keys.iv.hex(), keys.hp.hex()) == (key, iv, hp)


def test_header_mask_matches_rfc_9001_sample() -> None:
    """RFC 9001 A.2: client Initial header protection with the published sample and mask."""
    from twinlock.adapters.protocols.quic import _header_mask

    keys = initial_keys(VERSION_1, DCID, server=False)
    mask = _header_mask(keys.hp, bytes.fromhex("d1b1c98dd7689fb8ec11d242b123dc9b"))
    assert mask[:5].hex() == "437b9aec36"
