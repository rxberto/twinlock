"""`twinlock satellite` and `twinlock quantum` from the command line."""

import json
from pathlib import Path

import pytest

from twinlock import bench
from twinlock.cli import main

EXAMPLES = Path(__file__).resolve().parents[2] / "examples"


@pytest.fixture
def aliases(tmp_path: Path) -> Path:
    path = tmp_path / "aliases.toml"
    path.write_text(bench.ALIASES)
    return path


def test_satellite_hours_for_the_example_bank(
    aliases: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert main(["satellite", "--aliases", str(aliases), "--day", "2026-12-08", "--json"]) == 0
    found = json.loads(capsys.readouterr().out)
    low = next(r for r in found if "low_orbit" in r)
    results = {h["result"] for h in low["low_orbit"]["hours"]}
    assert "works" in results
    assert results - {"works"}
    assert not low["low_orbit"]["elements"]["stale"]
    geo = next(r for r in found if "geo" in r)
    assert geo["geo"]["round_trip_ms"]["origin"] == "modelled"


def test_satellite_table_warns_about_old_elements(
    aliases: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert main(["satellite", "--aliases", str(aliases), "--day", "2027-06-01",
                 "--change", "hybrid-mldsa87-full", "--client-cert"]) == 0  # fmt: skip
    out = capsys.readouterr().out
    assert "OLD: refresh them" in out
    assert "not known" in out  # old orbits: no hour is called working or broken
    assert "BREAKS" not in out


def test_satellite_remedies(aliases: Path, capsys: pytest.CaptureFixture[str]) -> None:
    day = ["satellite", "--aliases", str(aliases), "--day", "2026-12-08"]
    assert main([*day, "--change", "hybrid-mldsa65"]) == 0
    out = capsys.readouterr().out
    assert "PARTIAL" in out
    assert "Cheapest remedy that helps: resumption" in out
    # Resumption needs one full handshake first, which never gets through here.
    assert main([*day, "--change", "hybrid-mldsa87-full", "--client-cert"]) == 0
    out = capsys.readouterr().out
    assert "BREAKS" in out
    assert "No remedy on the list makes it work" in out


def test_satellite_refuses_a_day_far_away(aliases: Path) -> None:
    with pytest.raises(SystemExit):
        main(["satellite", "--aliases", str(aliases), "--day", "9999-12-31"])


def test_satellite_without_places_says_how_to_add_them(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    path = tmp_path / "a.toml"
    path.write_text('[[network]]\ncidr = "192.0.2.0/24"\nprofile = "fibre"\n')
    assert main(["satellite", "--aliases", str(path)]) == 0
    assert "latitude" in capsys.readouterr().out


def test_bad_place_is_refused(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    path = tmp_path / "a.toml"
    path.write_text('[[network]]\ncidr = "192.0.2.0/24"\nlatitude = 95\nlongitude = 0\n')
    assert main(["satellite", "--aliases", str(path)]) == 2
    assert "latitude" in capsys.readouterr().err


def test_quantum_risk_and_qkd(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["quantum", "risk", "--file", str(EXAMPLES / "quantum.toml")]) == 0
    out = capsys.readouterr().out
    assert "AT RISK" in out
    assert "Global Risk Institute" in out
    assert main(["quantum", "qkd", "--file", str(EXAMPLES / "qkd-metro.toml"), "--json"]) == 0
    data = json.loads(capsys.readouterr().out)
    assert {x["bits_per_second"]["origin"] for x in data["links"]} == {"modelled"}


def test_keyserver_over_http() -> None:
    from fastapi.testclient import TestClient

    from twinlock.adapters.keyserver_api import create_app

    client = TestClient(create_app())
    status = client.get("/KME_A/api/v1/keys/SAE_B/status").json()
    assert status["target_KME_ID"] == "KME_B"
    keys = client.post("/KME_A/api/v1/keys/SAE_B/enc_keys", json={"number": 2, "size": 128}).json()
    ids = [{"key_ID": k["key_ID"]} for k in keys["keys"]]
    back = client.post("/KME_B/api/v1/keys/SAE_A/dec_keys", json={"key_IDs": ids}).json()
    assert back["keys"] == keys["keys"]
    assert keys["keys"][0]["key"] != keys["keys"][1]["key"]  # random, not a counter
    again = client.post("/KME_B/api/v1/keys/SAE_A/dec_keys", json={"key_IDs": ids})
    assert again.status_code == 400
    assert "message" in again.json()
    assert client.get("/KME_C/api/v1/keys/SAE_B/status").status_code == 404
    assert client.get("/KME_A/api/v1/keys/SAE_B/enc_keys?size=100").status_code == 400
    extension = {"number": 1, "extension_mandatory": [{"x": 1}]}
    assert client.post("/KME_A/api/v1/keys/SAE_B/enc_keys", json=extension).status_code == 422
