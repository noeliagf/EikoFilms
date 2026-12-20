import uuid
from datetime import date

from httpx import AsyncClient

from app.services.stats import _months_back, get_stats
from tests.conftest import find_title


async def test_empty_stats(client: AsyncClient, auth) -> None:
    stats = (await client.get("/stats/me", headers=auth)).json()
    assert [t["completed"] for t in stats["by_type"]] == [0, 0, 0]
    assert stats["top_genres"] == []
    assert stats["movie_minutes_watched"] == 0
    assert stats["rating_distribution"] == [{"rating": r, "count": 0} for r in range(1, 11)]
    months = stats["completed_by_month"]
    assert len(months) == 12
    assert months[-1]["month"] == date.today().strftime("%Y-%m")
    assert all(m["movie"] == m["series"] == m["game"] == 0 for m in months)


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


async def test_rating_distribution(client: AsyncClient, auth, other_auth) -> None:
    dune = await find_title(client, auth, "dune", "movie")
    interstellar = await find_title(client, auth, "interstellar", "movie")
    zelda = await find_title(client, auth, "zelda", "game")
    for title, rating in ((dune, 9), (interstellar, 9), (zelda, 3)):
        await client.post(
            "/entries", json={"title_id": title["id"], "rating": rating}, headers=auth
        )
    await client.post("/entries", json={"title_id": dune["id"]}, headers=auth)  # no rating
    await client.post("/entries", json={"title_id": dune["id"], "rating": 1}, headers=other_auth)

    stats = (await client.get("/stats/me", headers=auth)).json()
    counts = {r["rating"]: r["count"] for r in stats["rating_distribution"]}
    assert list(counts) == list(range(1, 11))
    assert counts == {**dict.fromkeys(range(1, 11), 0), 9: 2, 3: 1}


async def test_completed_by_month(client: AsyncClient, auth, other_auth, titles, session_factory):
    """Completed only, by finish date (or log date), last 12 months, split by type."""
    movie, series, game = titles["The Martian"], titles["The Bear"], titles["Stardew Valley"]
    today = date(2026, 3, 15)
    rows = [
        (movie, "completed", "2026-03-01"),  # this month
        (series, "completed", "2026-03-31"),  # after "today": not yet
        (game, "completed", "2025-04-30"),  # first month of the window
        (movie, "completed", "2025-03-31"),  # 13 months ago: out
        (game, "dropped", "2026-02-10"),  # not completed
        (series, "completed", "2026-01-05"),
        (movie, "completed", "2026-01-20"),
    ]
    for title_id, status, finished in rows:
        body = {"title_id": title_id, "status": status, "finished_on": finished}
        response = await client.post("/entries", json=body, headers=auth)
        assert response.status_code == 201, response.text
    body = {"title_id": movie, "finished_on": "2026-03-02"}
    await client.post("/entries", json=body, headers=other_auth)

    user_id = (await client.get("/users/me", headers=auth)).json()["id"]
    async with session_factory() as session:
        months = (await get_stats(session, uuid.UUID(user_id), today)).completed_by_month

    assert [m.month for m in months][:2] == ["2025-04", "2025-05"]
    assert months[-1].month == "2026-03"
    nonzero = {m.month: (m.movie, m.series, m.game) for m in months if m.movie + m.series + m.game}
    assert nonzero == {"2025-04": (0, 0, 1), "2026-01": (1, 1, 0), "2026-03": (1, 0, 0)}


def test_months_back_crosses_the_year() -> None:
    assert _months_back(date(2026, 2, 28), 3) == [
        date(2025, 12, 1),
        date(2026, 1, 1),
        date(2026, 2, 1),
    ]
