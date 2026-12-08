"""A simulated key server with the interface of ETSI GS QKD 014 V1.1.1."""

import base64
import itertools

import pytest

from twinlock.core.keyserver import KeyServer, KeyServerError


def _counter_source(n: int) -> bytes:
    # A predictable source for the test; the real server gets random bytes.
    return bytes(itertools.islice(itertools.cycle(range(256)), n))


def _pair() -> tuple[KeyServer, KeyServer]:
    a = KeyServer("KME_A", "SAE_A", stored_bits=8192, source=_counter_source)
    b = a.peer("KME_B", "SAE_B")
    return a, b


def test_status_has_the_fields_of_table_9() -> None:
    a, _ = _pair()
    status = a.status("SAE_B")
    assert set(status) >= {
        "source_KME_ID", "target_KME_ID", "master_SAE_ID", "slave_SAE_ID", "key_size",
        "stored_key_count", "max_key_count", "max_key_per_request", "max_key_size",
        "min_key_size", "max_SAE_ID_count",
    }  # fmt: skip
    assert status["source_KME_ID"] == "KME_A"
    assert status["slave_SAE_ID"] == "SAE_B"


def test_both_ends_get_the_same_key_by_its_id() -> None:
    a, b = _pair()
    container = a.enc_keys("SAE_B", number=2, size=256)
    assert len(container["keys"]) == 2
    first = container["keys"][0]
    assert len(base64.b64decode(first["key"])) == 32
    again = b.dec_keys("SAE_A", [first["key_ID"]])
    assert again["keys"][0] == first


def test_a_key_is_handed_out_once_on_each_side() -> None:
    a, b = _pair()
    key = a.enc_keys("SAE_B")["keys"][0]
    b.dec_keys("SAE_A", [key["key_ID"]])
    with pytest.raises(KeyServerError):
        b.dec_keys("SAE_A", [key["key_ID"]])


def test_requests_beyond_the_limits_are_refused() -> None:
    a, _ = _pair()
    with pytest.raises(KeyServerError):
        a.enc_keys("SAE_B", size=100)  # not a multiple of 8
    with pytest.raises(KeyServerError):
        a.enc_keys("SAE_B", number=10_000)
    with pytest.raises(KeyServerError):
        a.enc_keys("SAE_OTHER")


def test_keys_run_out() -> None:
    a, _ = _pair()
    a.enc_keys("SAE_B", number=8, size=1024)  # 8192 bits
    with pytest.raises(KeyServerError, match="not enough key"):
        a.enc_keys("SAE_B")


def test_only_the_other_end_collects_a_key_and_ids_are_not_repeated() -> None:
    a, b = _pair()
    key = a.enc_keys("SAE_B")["keys"][0]["key_ID"]
    with pytest.raises(KeyServerError):
        a.dec_keys("SAE_B", [key])  # the server that gave it
    with pytest.raises(KeyServerError, match="different key IDs"):
        b.dec_keys("SAE_A", [key, key])
    assert b.dec_keys("SAE_A", [key])["keys"][0]["key_ID"] == key  # still there


def test_a_size_of_zero_is_refused() -> None:
    a, _ = _pair()
    with pytest.raises(KeyServerError):
        a.enc_keys("SAE_B", size=0)
