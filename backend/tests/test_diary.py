from datetime import UTC, datetime

from httpx import AsyncClient
from sqlalchemy import update

from app.models import DiaryEntry
from tests.conftest import find_title


async def log(client: AsyncClient, auth, **body):
    return await client.post("/entries", json=body, headers=auth)


async def test_log_movie(client: AsyncClient, auth) -> None:
    movie = await find_title(client, auth, "dune", "movie")
    response = await log(
        client, auth, title_id=movie["id"], finished_on="2026-12-15", rating=8, review="Epic."
    )
    assert response.status_code == 201
    entry = response.json()
    assert entry["status"] == "completed"
    assert entry["rating"] == 8
    assert entry["title"]["title"] == "Dune"


async def test_log_game_with_hours_and_platform(client: AsyncClient, auth) -> None:
    game = await find_title(client, auth, "zelda", "game")
    response = await log(
        client,
        auth,
        title_id=game["id"],
        status="in_progress",
        started_on="2026-11-01",
        platform="Nintendo Switch",
        hours_played="42.5",
    )
    assert response.status_code == 201
    assert response.json()["hours_played"] == 42.5


async def test_rating_out_of_range(client: AsyncClient, auth) -> None:
    movie = await find_title(client, auth, "dune", "movie")
    response = await log(client, auth, title_id=movie["id"], rating=11)
    assert response.status_code == 422


async def test_finish_before_start_is_rejected(client: AsyncClient, auth) -> None:
    movie = await find_title(client, auth, "dune", "movie")
    response = await log(
        client, auth, title_id=movie["id"], started_on="2026-12-10", finished_on="2026-12-01"
    )
    assert response.status_code == 422


async def test_unknown_title(client: AsyncClient, auth) -> None:
    response = await log(client, auth, title_id="00000000-0000-0000-0000-000000000000")
    assert response.status_code == 404


async def test_list_is_most_recent_first_and_filterable(client: AsyncClient, auth) -> None:
    dune = await find_title(client, auth, "dune", "movie")
    interstellar = await find_title(client, auth, "interstellar", "movie")
    game = await find_title(client, auth, "zelda", "game")
    await log(client, auth, title_id=interstellar["id"], finished_on="2026-01-10")
    await log(client, auth, title_id=dune["id"], finished_on="2026-12-01")
    await log(client, auth, title_id=game["id"], status="in_progress", started_on="2026-06-01")

    page = (await client.get("/entries", headers=auth)).json()
    assert page["total"] == 3
    assert [e["title"]["title"] for e in page["items"]] == [
        "Dune",
        "The Legend of Zelda: Breath of the Wild",
        "Interstellar",
    ]

    games = (await client.get("/entries", params={"type": "game"}, headers=auth)).json()
    assert games["total"] == 1
    playing = (await client.get("/entries", params={"status": "in_progress"}, headers=auth)).json()
    assert playing["items"][0]["title"]["type"] == "game"

    second = (await client.get("/entries", params={"limit": 1, "offset": 1}, headers=auth)).json()
    assert len(second["items"]) == 1
    assert second["total"] == 3


async def test_patch_changes_only_sent_fields(client: AsyncClient, auth) -> None:
    game = await find_title(client, auth, "zelda", "game")
    entry = (
        await log(client, auth, title_id=game["id"], status="in_progress", platform="Switch")
    ).json()

    response = await client.patch(
        f"/entries/{entry['id']}",
        json={"status": "completed", "finished_on": "2026-12-16", "rating": 10},
        headers=auth,
    )
    assert response.status_code == 200
    updated = response.json()
    assert updated["status"] == "completed"
    assert updated["rating"] == 10
    assert updated["platform"] == "Switch"  # untouched

    cleared = await client.patch(f"/entries/{entry['id']}", json={"rating": None}, headers=auth)
    assert cleared.json()["rating"] is None


async def test_patch_rejects_inconsistent_dates(client: AsyncClient, auth) -> None:
    movie = await find_title(client, auth, "dune", "movie")
    entry = (await log(client, auth, title_id=movie["id"], finished_on="2026-12-01")).json()
    response = await client.patch(
        f"/entries/{entry['id']}", json={"started_on": "2026-12-20"}, headers=auth
    )
    assert response.status_code == 422


async def test_patch_rejects_null_status(client: AsyncClient, auth) -> None:
    movie = await find_title(client, auth, "dune", "movie")
    entry = (await log(client, auth, title_id=movie["id"])).json()
    response = await client.patch(f"/entries/{entry['id']}", json={"status": None}, headers=auth)
    assert response.status_code == 422


async def test_delete(client: AsyncClient, auth) -> None:
    movie = await find_title(client, auth, "dune", "movie")
    entry = (await log(client, auth, title_id=movie["id"])).json()
    assert (await client.delete(f"/entries/{entry['id']}", headers=auth)).status_code == 204
    assert (await client.get(f"/entries/{entry['id']}", headers=auth)).status_code == 404


async def test_entries_are_private(client: AsyncClient, auth, other_auth) -> None:
    movie = await find_title(client, auth, "dune", "movie")
    entry = (await log(client, auth, title_id=movie["id"])).json()

    assert (await client.get(f"/entries/{entry['id']}", headers=other_auth)).status_code == 404
    patch = await client.patch(f"/entries/{entry['id']}", json={"rating": 1}, headers=other_auth)
    assert patch.status_code == 404
    assert (await client.delete(f"/entries/{entry['id']}", headers=other_auth)).status_code == 404
    assert (await client.get("/entries", headers=other_auth)).json()["total"] == 0


async def test_logging_removes_from_watchlist(client: AsyncClient, auth) -> None:
    movie = await find_title(client, auth, "dune", "movie")
    await client.post("/watchlist", json={"title_id": movie["id"]}, headers=auth)
    await log(client, auth, title_id=movie["id"])
    assert (await client.get("/watchlist", headers=auth)).json() == []


async def test_dropping_keeps_watchlist(client: AsyncClient, auth) -> None:
    movie = await find_title(client, auth, "dune", "movie")
    await client.post("/watchlist", json={"title_id": movie["id"]}, headers=auth)
    await log(client, auth, title_id=movie["id"], status="dropped")
    assert len((await client.get("/watchlist", headers=auth)).json()) == 1


async def test_ties_have_a_stable_order_across_pages(
    client: AsyncClient, auth, session_factory
) -> None:
    """Entries with the same dates (e.g. logged in one transaction) page without repeats."""
    titles = [
        await find_title(client, auth, "dune", "movie"),
        await find_title(client, auth, "interstellar", "movie"),
        await find_title(client, auth, "dune", "series"),
    ]
    for title in titles:
        await log(client, auth, title_id=title["id"], status="dropped")
    async with session_factory() as session:
        same = datetime(2026, 12, 20, 12, 0, tzinfo=UTC)
        await session.execute(update(DiaryEntry).values(created_at=same))
        await session.commit()

    pages = [
        (await client.get("/entries", params={"limit": 1, "offset": i}, headers=auth)).json()[
            "items"
        ][0]
        for i in range(3)
    ]
    ids = [e["id"] for e in pages]
    assert len(set(ids)) == 3
    assert ids == sorted(ids, reverse=True)
