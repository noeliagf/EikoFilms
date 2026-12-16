from httpx import AsyncClient

from tests.conftest import find_title


async def test_empty_stats(client: AsyncClient, auth) -> None:
    stats = (await client.get("/stats/me", headers=auth)).json()
    assert [t["completed"] for t in stats["by_type"]] == [0, 0, 0]
    assert stats["top_genres"] == []
    assert stats["movie_minutes_watched"] == 0


async def test_stats(client: AsyncClient, auth, other_auth) -> None:
    dune = await find_title(client, auth, "dune", "movie")
    await client.get(f"/titles/{dune['id']}", headers=auth)  # loads runtime (155 min)
    interstellar = await find_title(client, auth, "interstellar", "movie")
    zelda = await find_title(client, auth, "zelda", "game")

    await client.post("/entries", json={"title_id": dune["id"], "rating": 9}, headers=auth)
    await client.post("/entries", json={"title_id": interstellar["id"], "rating": 6}, headers=auth)
    await client.post(
        "/entries",
        json={"title_id": zelda["id"], "status": "in_progress", "hours_played": "30"},
        headers=auth,
    )
    # Another user's activity must not count.
    await client.post("/entries", json={"title_id": dune["id"], "rating": 1}, headers=other_auth)

    stats = (await client.get("/stats/me", headers=auth)).json()
    by_type = {t["type"]: t for t in stats["by_type"]}
    assert by_type["movie"]["completed"] == 2
    assert by_type["movie"]["average_rating"] == 7.5
    assert by_type["game"]["in_progress"] == 1
    assert by_type["game"]["hours_played"] == 30
    assert stats["movie_minutes_watched"] == 155
    assert stats["top_genres"][0] == {"genre": "Science Fiction", "count": 2}
