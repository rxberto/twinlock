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


def test_a_missing_extra_is_explained(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setitem(sys.modules, "uvicorn", None)
    with pytest.raises(api.APIMissingError, match="twinlock\\[api\\]"):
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
