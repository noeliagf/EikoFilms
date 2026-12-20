"""Phase 5: the MCP server, driven by a real MCP client (in-process, and over stdio)."""

import asyncio
import os
import sys
import uuid

import pytest
from mcp import Client, StdioServerParameters

from app.assistant.tools import TOOL_SCHEMAS
from app.mcp_server.server import build_server
from tests.conftest import TEST_DATABASE_URL

READ_TOOLS = {t["name"] for t in TOOL_SCHEMAS}
WRITE_TOOLS = {"log_entry", "add_to_watchlist"}


@pytest.fixture
def connect(session_factory, embedder):
    """An MCP client connected to the server, acting as `email` (Ada by default)."""

    def _connect(email: str = "ada@example.com") -> Client:
        return Client(build_server(session_factory, embedder, email))

    return _connect


@pytest.fixture
async def ada(client, auth) -> None:
    """Ada is registered, with an empty diary."""


async def call(client: Client, tool: str, **arguments) -> dict:
    result = await client.call_tool(tool, arguments)
    assert not result.is_error, result.content[0].text
    return result.structured_content


async def call_error(client: Client, tool: str, **arguments) -> str:
    result = await client.call_tool(tool, arguments)
    assert result.is_error
    return result.content[0].text


def names(items: list[dict]) -> list[str]:
    return [i["title"] for i in items]


async def test_tools_and_their_hints(connect):
    async with connect() as client:
        tools = {t.name: t for t in (await client.list_tools()).tools}

    assert set(tools) == READ_TOOLS | WRITE_TOOLS
    for name in READ_TOOLS:
        assert tools[name].annotations.read_only_hint is True, name
    for name in WRITE_TOOLS:
        hints = tools[name].annotations
        # Clients ask before running these; nothing is overwritten or deleted.
        assert hints.read_only_hint is False and hints.destructive_hint is False, name
        assert tools[name].input_schema["required"] == ["title_id"], name
    # The client sees the limits too, so the model can get the arguments right first time.
    rating = tools["log_entry"].input_schema["properties"]["rating"]["anyOf"][0]
    assert (rating["minimum"], rating["maximum"]) == (1, 10)


async def test_reads_the_users_diary(connect, diary, client, other_auth, titles):
    # Grace's entries must never show up for Ada.
    response = await client.post(
        "/entries", json={"title_id": titles["Stardew Valley"], "rating": 7}, headers=other_auth
    )
    assert response.status_code == 201

    async with connect() as mcp:
        everything = await call(mcp, "get_my_diary")
        loved = await call(mcp, "get_my_diary", min_rating=9)
        series = await call(mcp, "get_my_diary", type="series")
        watchlist = await call(mcp, "get_my_watchlist")
        stats = await call(mcp, "get_my_stats")

    assert everything["total_entries"] == 3
    assert sorted(names(everything["entries"])) == ["Arrival", "The Bear", "The Martian"]
    assert sorted(names(loved["entries"])) == ["Arrival", "The Martian"]
    assert names(series["entries"]) == ["The Bear"]
    assert names(watchlist["items"]) == ["Stardew Valley"]
    assert stats["watchlist_size"] == 1

    async with connect("grace@example.com") as mcp:
        grace = await call(mcp, "get_my_diary")
    assert names(grace["entries"]) == ["Stardew Valley"]


async def test_search_marks_what_the_user_has(connect, diary):
    async with connect() as mcp:
        results = (await call(mcp, "search_catalog", query="farming game", limit=15))["results"]

    by_name = {r["title"]: r for r in results}
    assert by_name["Stardew Valley"]["on_watchlist"] is True
    assert by_name["The Martian"]["already_logged"] is True
    assert by_name["Stardew Valley"]["already_logged"] is False
    assert by_name["The Martian"]["on_watchlist"] is False


async def test_get_title(connect, ada, titles):
    async with connect() as mcp:
        details = await call(mcp, "get_title", title_id=titles["Arrival"])

    assert details["title"] == "Arrival"
    assert details["overview"]


async def test_bad_title_ids_are_tool_errors(connect, ada):
    async with connect() as mcp:
        assert "not a valid title id" in await call_error(mcp, "get_title", title_id="dune")
        missing = str(uuid.uuid4())
        assert "No title with id" in await call_error(mcp, "get_title", title_id=missing)
        assert "Title not found" in await call_error(mcp, "log_entry", title_id=missing)
        assert "Title not found" in await call_error(mcp, "add_to_watchlist", title_id=missing)


async def test_log_entry(connect, diary, client, auth, titles):
    async with connect() as mcp:
        logged = await call(
            mcp,
            "log_entry",
            title_id=titles["Stardew Valley"],
            status="in_progress",
            rating=8,
            hours_played=12.5,
        )

    assert logged["title"] == "Stardew Valley"
    assert logged["status"] == "in_progress" and logged["rating"] == 8
    # The REST API sees it, and starting it took it off the watchlist.
    entries = (await client.get("/entries", headers=auth)).json()["items"]
    stardew = next(e for e in entries if e["title"]["title"] == "Stardew Valley")
    assert stardew["id"] == logged["entry_id"]
    assert float(stardew["hours_played"]) == 12.5
    assert (await client.get("/watchlist", headers=auth)).json() == []


@pytest.mark.parametrize(
    ("arguments", "problem"),
    [
        ({"rating": 11}, "less than or equal to 10"),
        ({"status": "watched"}, "completed"),
        ({"finished_on": "yesterday"}, "date"),
    ],
)
async def test_log_entry_validates_its_input(
    connect, ada, titles, client, auth, arguments, problem
):
    async with connect() as mcp:
        error = await call_error(mcp, "log_entry", title_id=titles["Arrival"], **arguments)

    assert problem in error
    assert (await client.get("/entries", headers=auth)).json()["items"] == []


async def test_add_to_watchlist(connect, ada, titles, client, auth):
    async with connect() as mcp:
        saved = await call(
            mcp, "add_to_watchlist", title_id=titles["Arrival"], priority=5, note="For Sunday"
        )
        again = await call_error(mcp, "add_to_watchlist", title_id=titles["Arrival"])

    assert saved == {
        "title_id": titles["Arrival"],
        "title": "Arrival",
        "type": "movie",
        "year": saved["year"],
        "genres": saved["genres"],
        "priority": 5,
        "note": "For Sunday",
    }
    assert "already in the watchlist" in again
    [item] = (await client.get("/watchlist", headers=auth)).json()
    assert item["note"] == "For Sunday"


async def test_unknown_user(connect, titles):
    async with connect("nobody@example.com") as mcp:
        error = await call_error(mcp, "get_my_stats")
        write = await call_error(mcp, "log_entry", title_id=titles["Arrival"])

    assert "No EikoFilms user with email 'nobody@example.com'" in error
    assert "No EikoFilms user" in write


async def test_email_is_normalized(connect, diary):
    async with connect("  ADA@Example.com ") as mcp:
        stats = await call(mcp, "get_my_stats")

    assert stats["watchlist_size"] == 1


async def test_prompts(connect):
    async with connect() as mcp:
        prompts = {p.name for p in (await mcp.list_prompts()).prompts}
        recommend = await mcp.get_prompt("recommend", {"mood": "cozy", "type": "game"})

    assert prompts == {"recommend", "year_in_review"}
    text = recommend.messages[0].content.text
    assert "three games" in text and "Mood: cozy" in text


def _stdio(env: dict[str, str]) -> StdioServerParameters:
    return StdioServerParameters(
        command=sys.executable,
        args=["-m", "app.mcp_server"],
        env={**os.environ, "DATABASE_URL": TEST_DATABASE_URL, **env},
    )


async def test_over_stdio(diary):
    """The real entry point, as Claude Code or Claude Desktop start it."""
    async with Client(_stdio({"MCP_USER_EMAIL": "ada@example.com"})) as mcp:
        tools = {t.name for t in (await mcp.list_tools()).tools}
        stats = await call(mcp, "get_my_stats")

    assert tools == READ_TOOLS | WRITE_TOOLS
    assert stats["watchlist_size"] == 1


async def test_stdio_needs_a_user():
    process = await asyncio.create_subprocess_exec(
        sys.executable,
        "-m",
        "app.mcp_server",
        env={**os.environ, "MCP_USER_EMAIL": ""},
        stderr=asyncio.subprocess.PIPE,
    )
    _, stderr = await process.communicate()

    assert process.returncode == 1
    assert b"Set MCP_USER_EMAIL" in stderr
