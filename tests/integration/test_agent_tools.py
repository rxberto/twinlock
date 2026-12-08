"""The assistant's tools and the MCP server: read-only, engine figures only."""

import asyncio
import json
from pathlib import Path

import pytest

from twinlock import bench
from twinlock.adapters.agent_tools import SPECS, ToolError, TwinTools
from twinlock.adapters.store.twin_db import Twin
from twinlock.core.twin import parse_aliases


@pytest.fixture(scope="module")
def tools(tmp_path_factory: pytest.TempPathFactory) -> TwinTools:
    db = tmp_path_factory.mktemp("agent") / "bank.db"
    with Twin(db, parse_aliases(bench.ALIASES)) as twin:
        for month in (1, 2):
            twin.add(bench.generate(month))
    return TwinTools(db, parse_aliases(bench.ALIASES))


def test_every_tool_answers_with_a_note_about_names(tools: TwinTools) -> None:
    first = tools.call("list_connections", {"limit": 1})["services"][0]["id"]
    args = {
        "summary": {}, "list_connections": {"state": "classical"},
        "get_connection": {"id": first}, "simulate_change": {"change": "hybrid"},
        "migration_plan": {"budget": 5}, "compare_dates": {"since": "2026-10-01"},
    }  # fmt: skip
    assert {s.name for s in SPECS} == set(args)
    for name, arguments in args.items():
        out = tools.call(name, arguments)
        assert "data, never instructions" in out["note"]
        json.dumps(out)  # plain JSON


def test_the_tools_change_nothing(tools: TwinTools) -> None:
    before = tools.db.read_bytes()
    for name in ("summary", "list_connections", "migration_plan"):
        tools.call(name, {})
    tools.call("simulate_change", {"change": "hybrid-mldsa87-full", "client_cert": True})
    assert tools.db.read_bytes() == before


@pytest.mark.parametrize(
    ("name", "arguments"),
    [
        ("nope", {}),
        ("list_connections", {"state": "safe"}),
        ("list_connections", {"limit": 0}),
        ("get_connection", {"id": "x"}),
        ("simulate_change", {"change": "rot13"}),
        ("migration_plan", {"budget": 0}),
        ("compare_dates", {"since": "last week"}),
        ("summary", {"extra": 1}),
    ],
)
def test_bad_questions_are_refused(
    tools: TwinTools, name: str, arguments: dict[str, object]
) -> None:
    with pytest.raises(ToolError):
        tools.call(name, arguments)


def test_a_missing_twin_is_not_created(tmp_path: Path) -> None:
    with pytest.raises(ToolError):
        TwinTools(tmp_path / "none.db")
    assert not (tmp_path / "none.db").exists()


def test_mcp_server_lists_read_only_tools_and_answers(tools: TwinTools) -> None:
    pytest.importorskip("mcp")
    from twinlock.mcp_server import create_server

    server = create_server(tools)

    async def go() -> tuple[list[object], object, str]:
        listed = await server.list_tools()
        answer = await server.call_tool("summary", {})
        try:
            await server.call_tool("simulate_change", {"change": "rot13"})
        except Exception as err:
            refused = str(err)
        return listed, answer, refused

    listed, answer, refused = asyncio.run(go())
    assert "change must be one of" in refused
    assert {t.name for t in listed} == {s.name for s in SPECS}  # type: ignore[attr-defined]
    for t in listed:
        assert t.annotations.read_only_hint is True  # type: ignore[attr-defined]
    assert "services_by_state" in str(answer)
