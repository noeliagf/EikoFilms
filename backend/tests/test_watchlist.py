from httpx import AsyncClient

from tests.conftest import find_title


async def test_add_list_update_remove(client: AsyncClient, auth) -> None:
    dune = await find_title(client, auth, "dune", "movie")
    zelda = await find_title(client, auth, "zelda", "game")
    series = await find_title(client, auth, "prophecy", "series")

    for title, priority in ((dune, 0), (zelda, 5), (series, 0)):
        response = await client.post(
            "/watchlist", json={"title_id": title["id"], "priority": priority}, headers=auth
        )
        assert response.status_code == 201

    items = (await client.get("/watchlist", headers=auth)).json()
    # Highest priority first, then oldest first.
    assert [i["title"]["title"] for i in items] == [
        "The Legend of Zelda: Breath of the Wild",
        "Dune",
        "Dune: Prophecy",
    ]

    games = (await client.get("/watchlist", params={"type": "game"}, headers=auth)).json()
    assert len(games) == 1

    response = await client.patch(
        f"/watchlist/{series['id']}",
        json={"priority": 10, "note": "Before season 2"},
        headers=auth,
    )
    assert response.json()["priority"] == 10
    assert response.json()["note"] == "Before season 2"
    assert (await client.get("/watchlist", headers=auth)).json()[0]["title"]["id"] == series["id"]

    assert (await client.delete(f"/watchlist/{dune['id']}", headers=auth)).status_code == 204
    assert len((await client.get("/watchlist", headers=auth)).json()) == 2


async def test_add_twice_is_conflict(client: AsyncClient, auth) -> None:
    dune = await find_title(client, auth, "dune", "movie")
    await client.post("/watchlist", json={"title_id": dune["id"]}, headers=auth)
    response = await client.post("/watchlist", json={"title_id": dune["id"]}, headers=auth)
    assert response.status_code == 409


async def test_watchlist_is_private(client: AsyncClient, auth, other_auth) -> None:
    dune = await find_title(client, auth, "dune", "movie")
    await client.post("/watchlist", json={"title_id": dune["id"]}, headers=auth)
    assert (await client.get("/watchlist", headers=other_auth)).json() == []
    response = await client.delete(f"/watchlist/{dune['id']}", headers=other_auth)
    assert response.status_code == 404
