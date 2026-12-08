"""The local API: only this machine, only its own pages, read-only, and its contract."""

import sys
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from twinlock import bench
from twinlock.adapters import api
from twinlock.adapters.store.twin_db import Twin
from twinlock.core.priority import parse_weights
from twinlock.core.twin import parse_aliases

CONTRACT = Path(__file__).resolve().parents[2] / "docs" / "schema" / "twin-api.json"


@pytest.fixture(scope="module")
def client(tmp_path_factory: pytest.TempPathFactory) -> TestClient:
    path = tmp_path_factory.mktemp("api") / "bank.db"
    with Twin(path, parse_aliases(bench.ALIASES)) as twin:
        for month in (1, 2):
            twin.add(bench.generate(month))
    app = api.create_app(path, parse_aliases(bench.ALIASES))
    return TestClient(app, base_url="http://127.0.0.1:8765")


def test_questions(client: TestClient) -> None:
    summary = client.get("/api/v1/summary").json()
    assert summary["machines_active"] == 198
    assert summary["services"]["pq"] > 0
    changes = client.get(
        "/api/v1/changes", params={"since": "2026-10-31T23:59:59Z", "until": "2026-11-30T23:59:59Z"}
    ).json()
    assert len(changes) == len(bench.CHANGES_1_TO_2)
    deps = client.get("/api/v1/dependents", params={"target": "atm-switch.example"}).json()
    assert len(deps) == 57
    top = client.get("/api/v1/priorities", params={"top": 1}).json()[0]
    assert top["subject"].startswith("atm-switch.example")
    assert {t["origin"] for t in top["terms"]} == {"assumed"}
    assert len(client.get("/api/v1/machines").json()) == 201
    assert client.get("/api/v1/services").status_code == 200
    assert client.get("/api/v1/links").status_code == 200


def test_a_foreign_host_header_is_refused(client: TestClient) -> None:
    """DNS rebinding: a page on evil.example pointing its name at 127.0.0.1."""
    response = client.get("/api/v1/summary", headers={"Host": "evil.example"})
    assert response.status_code == 400
    assert client.get("/api/v1/summary", headers={"Host": "localhost:8765"}).status_code == 200


@pytest.mark.parametrize(
    "origin",
    [
        "https://evil.example",
        "http://127.0.0.1.evil.example",
        "http://localhost.evil.example:80",
        "null",
    ],
)
def test_other_origins_are_refused(client: TestClient, origin: str) -> None:
    response = client.get("/api/v1/summary", headers={"Origin": origin})
    assert response.status_code == 403
    assert "access-control-allow-origin" not in response.headers


def test_no_cors_even_for_preflight(client: TestClient) -> None:
    response = client.options(
        "/api/v1/summary",
        headers={"Origin": "https://evil.example", "Access-Control-Request-Method": "GET"},
    )
    assert response.status_code == 403
    assert "access-control-allow-origin" not in response.headers


def test_own_origin_and_security_headers(client: TestClient) -> None:
    response = client.get("/api/v1/summary", headers={"Origin": "http://127.0.0.1:8765"})
    assert response.status_code == 200
    assert response.headers["x-content-type-options"] == "nosniff"
    assert response.headers["cache-control"] == "no-store"
    assert "default-src 'none'" in response.headers["content-security-policy"]


@pytest.mark.parametrize("method", ["POST", "PUT", "PATCH", "DELETE", "HEAD", "OPTIONS", "TRACE"])
def test_only_get(client: TestClient, method: str) -> None:
    assert client.request(method, "/api/v1/summary").status_code == 405


def test_every_number_says_where_it_comes_from(client: TestClient) -> None:
    summary = client.get("/api/v1/summary").json()
    numbers = {
        k for k, v in summary.items() if isinstance(v, int | float | dict) and k != "origins"
    }
    assert set(summary["origins"]) == numbers
    assert summary["origins"]["forget_after_days"].startswith("assumed")
    assert summary["origins"]["machines_active"] == "measured"


def test_a_broken_install_is_explained(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setitem(sys.modules, "uvicorn", None)  # comes with Twinlock since 1.0
    with pytest.raises(api.APIMissingError, match="reinstall"):
        api.serve(tmp_path / "t.db", parse_aliases(""), parse_weights(), 9999)


def test_it_only_listens_on_this_machine(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    calls: list[dict[str, Any]] = []
    monkeypatch.setattr("uvicorn.run", lambda app, **kw: calls.append(kw))
    api.serve(tmp_path / "t.db", parse_aliases(""), parse_weights(), 9999)
    assert calls[0]["host"] == "127.0.0.1"
    assert api.HOST == "127.0.0.1"


def test_the_contract_is_current() -> None:
    """docs/schema/twin-api.json is what the interface's types come from."""
    assert CONTRACT.read_text(encoding="utf-8") == api.contract(), (
        "regenerate with: uv run python -m twinlock.adapters.api > docs/schema/twin-api.json"
    )


def test_with_a_port_only_that_port_is_this_origin(tmp_path: Path) -> None:
    assert api._local_origin("http://127.0.0.1:8765", 8765)
    assert api._local_origin("http://localhost:8765", 8765)
    assert not api._local_origin("http://localhost:1", 8765)
    assert not api._local_origin("http://127.0.0.1", 8765)
    assert not api._local_origin("http://127.0.0.1:87650", 8765)


EXAMPLES = Path(__file__).resolve().parents[2] / "examples"
SCAN = {api.SCAN_HEADER: "scan"}


@pytest.fixture(scope="module")
def ui(tmp_path_factory: pytest.TempPathFactory) -> TestClient:
    """The app as `twinlock ui` runs it: interface files and the capture reader."""
    from twinlock.twin_cli import scan_to_json

    folder = tmp_path_factory.mktemp("ui")
    (folder / "index.html").write_text("<!doctype html><title>Twinlock</title>", "utf-8")
    path = folder / "bank.db"
    with Twin(path, parse_aliases(bench.ALIASES)) as twin:
        twin.add(bench.generate(1))
    app = api.create_app(path, port=8765, static=folder, scanner=scan_to_json)
    return TestClient(app, base_url="http://127.0.0.1:8765")


def test_the_report_comes_from_the_twin(client: TestClient) -> None:
    html = client.get("/api/v1/report")
    assert html.status_code == 200
    assert html.headers["content-security-policy"] == api.REPORT_CSP
    assert "atm-switch.example" in html.text
    assert "<script" not in html.text
    md = client.get("/api/v1/report", params={"format": "md"})
    assert md.headers["content-disposition"].startswith("attachment")
    assert client.get("/api/v1/report", params={"format": "exe"}).status_code == 422


def test_the_interface_is_served_with_a_strict_policy(ui: TestClient) -> None:
    page = ui.get("/")
    assert page.status_code == 200
    assert page.headers["content-security-policy"] == api.UI_CSP
    assert "connect-src 'self'" in api.UI_CSP
    assert (
        ui.get("/api/v1/summary")
        .headers["content-security-policy"]
        .startswith("default-src 'none'")
    )


def test_a_dropped_capture_is_read_and_not_kept(ui: TestClient, tmp_path: Path) -> None:
    import tempfile

    before = set(Path(tempfile.gettempdir()).glob("twinlock-*"))
    answer = ui.post(
        "/api/v1/scan", content=(EXAMPLES / "office.pcapng").read_bytes(), headers=SCAN
    )
    assert answer.status_code == 200
    connections = answer.json()["connections"]
    assert len(connections) == 8
    assert {c["state"] for c in connections} == {"pq", "classical", "unknown"}
    assert set(Path(tempfile.gettempdir()).glob("twinlock-*")) == before


def test_reading_a_capture_needs_the_header_and_this_origin(ui: TestClient) -> None:
    data = (EXAMPLES / "office.pcapng").read_bytes()
    assert ui.post("/api/v1/scan", content=data).status_code == 403
    foreign = {**SCAN, "Origin": "http://203.0.113.9"}
    assert ui.post("/api/v1/scan", content=data, headers=foreign).status_code == 403
    other_port = {**SCAN, "Origin": "http://127.0.0.1:9999"}
    assert ui.post("/api/v1/scan", content=data, headers=other_port).status_code == 403
    assert ui.get("/api/v1/scan").status_code == 405
    assert ui.post("/api/v1/summary", headers=SCAN).status_code == 405


def test_bad_captures_are_explained(ui: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    corrupt = ui.post("/api/v1/scan", content=b"this is not a capture" * 10, headers=SCAN)
    assert corrupt.status_code == 422
    assert "not a capture Twinlock can read" in corrupt.json()["detail"]
    assert ui.post("/api/v1/scan", content=b"", headers=SCAN).status_code == 422
    monkeypatch.setattr(api, "MAX_CAPTURE", 1000)
    data = (EXAMPLES / "office.pcapng").read_bytes()
    assert ui.post("/api/v1/scan", content=data, headers=SCAN).status_code == 413


def test_without_the_reader_there_is_no_scan(client: TestClient) -> None:
    assert client.post("/api/v1/scan", content=b"x", headers=SCAN).status_code == 404


def test_what_if_covers_every_link_and_says_where_numbers_come_from(client: TestClient) -> None:
    sim = client.get("/api/v1/simulate", params={"change": "hybrid-mldsa87-full",
                                                  "client_cert": "true"}).json()  # fmt: skip
    links = client.get("/api/v1/links").json()
    assert len(sim["links"]) == len(links) == sum(sim["counts"].values())
    assert sim["origin"].startswith("modelled")
    cases = {c["id"]: c for c in sim["cases"]}
    assert all(link["case"] in cases for link in sim["links"])
    for case in cases.values():
        for number in case["inputs"]:
            assert number["origin"] in {"measured", "modelled", "assumed"}
        for timing in (case["today"], case["after"]):
            assert timing is None or timing["origin"] == "modelled"
    # Cash machines on narrowband satellite give up after 10 s: this change breaks them.
    narrow = [c for c in cases.values() if c["profile"] == "iot_satellite"]
    assert narrow
    assert all(c["result"] == "breaks" for c in narrow)
    # SSH is not modelled: an honest "unknown", never "works".
    assert any(c["result"] == "unknown" and c["cause"] == "not_modelled" for c in cases.values())


def test_what_if_refuses_changes_it_does_not_know(client: TestClient) -> None:
    assert client.get("/api/v1/simulate", params={"change": "rot13"}).status_code == 422


def test_satellite_hours_of_the_example_cash_machines(client: TestClient) -> None:
    body = client.get("/api/v1/satellite", params={"day": "2026-12-08"}).raise_for_status().json()
    low = next(n for n in body["networks"] if n["low_orbit"])["low_orbit"]
    assert len(low["hours"]) == 24
    results = {h["result"] for h in low["hours"]}
    assert "works" in results
    assert results - {"works"}
    assert all(h["why"] for h in low["hours"])
    assert low["timeout_s"]["origin"] == "assumed"
    geo = next(n for n in body["networks"] if n["geo"])["geo"]
    assert geo["round_trip_ms"]["origin"] == "modelled"


def test_satellite_rejects_a_bad_day(client: TestClient) -> None:
    assert client.get("/api/v1/satellite", params={"day": "2026-13-40"}).status_code == 422
    assert client.get("/api/v1/satellite", params={"day": "tomorrow"}).status_code == 422


def test_plan_of_the_example_bank(client: TestClient) -> None:
    body = client.get("/api/v1/plan", params={"budget": 5}).raise_for_status().json()
    assert body["budget"] == {
        "value": 5,
        "origin": "assumed",
        "source": "tasks per wave, set by the user",
    }
    done: set[str] = set()
    for wave in body["waves"]:
        assert len(wave["tasks"]) <= 5
        for task in wave["tasks"]:
            assert set(task["after"]) <= done
        done |= {t["id"] for t in wave["tasks"]}
    assert len(done) == body["tasks"] > 0
    assert client.get("/api/v1/plan", params={"budget": 0}).status_code == 422
