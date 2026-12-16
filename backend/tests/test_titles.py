from httpx import AsyncClient

from tests.conftest import find_title
from tests.fakes import FakeProvider


async def test_search_requires_auth(client: AsyncClient) -> None:
    response = await client.get("/titles/search", params={"q": "dune"})
    assert response.status_code == 401


async def test_search_all_types_mixes_results(client: AsyncClient, auth) -> None:
    response = await client.get("/titles/search", params={"q": "dune"}, headers=auth)
    assert response.status_code == 200
    types = [t["type"] for t in response.json()]
    assert sorted(types) == ["game", "movie", "series"]


async def test_search_by_type(client: AsyncClient, auth) -> None:
    response = await client.get(
        "/titles/search", params={"q": "dune", "type": "game"}, headers=auth
    )
    [game] = response.json()
    assert game["title"] == "Dune: Awakening"
    assert game["source"] == "igdb"
    assert game["platforms"] == ["PC"]


async def test_repeated_search_reuses_cached_title(client: AsyncClient, auth) -> None:
    first = await find_title(client, auth, "dune", "movie")
    second = await find_title(client, auth, "dune", "movie")
    assert first["id"] == second["id"]


async def test_get_title_fetches_details_once(client: AsyncClient, auth, tmdb: FakeProvider):
    movie = await find_title(client, auth, "dune", "movie")
    assert movie["runtime_minutes"] is None  # search results are partial

    response = await client.get(f"/titles/{movie['id']}", headers=auth)
    assert response.status_code == 200
    detail = response.json()
    assert detail["runtime_minutes"] == 155
    assert detail["creators"] == ["Denis Villeneuve"]
    assert detail["year"] == 2021

    await client.get(f"/titles/{movie['id']}", headers=auth)
    assert tmdb.detail_calls == 1  # second time comes from the database


async def test_search_does_not_erase_details(client: AsyncClient, auth) -> None:
    movie = await find_title(client, auth, "dune", "movie")
    await client.get(f"/titles/{movie['id']}", headers=auth)
    again = await find_title(client, auth, "dune", "movie")
    assert again["runtime_minutes"] == 155


async def test_get_title_serves_cache_when_provider_is_down(
    client: AsyncClient, auth, tmdb: FakeProvider
) -> None:
    movie = await find_title(client, auth, "dune", "movie")
    tmdb.fail = True
    response = await client.get(f"/titles/{movie['id']}", headers=auth)
    assert response.status_code == 200
    assert response.json()["title"] == "Dune"


async def test_search_partial_failure_returns_other_results(
    client: AsyncClient, auth, igdb: FakeProvider
) -> None:
    igdb.fail = True
    response = await client.get("/titles/search", params={"q": "dune"}, headers=auth)
    assert response.status_code == 200
    assert {t["type"] for t in response.json()} == {"movie", "series"}


async def test_search_total_failure_is_503(client: AsyncClient, auth, igdb: FakeProvider):
    igdb.fail = True
    response = await client.get(
        "/titles/search", params={"q": "zelda", "type": "game"}, headers=auth
    )
    assert response.status_code == 503


async def test_unknown_title_is_404(client: AsyncClient, auth) -> None:
    response = await client.get("/titles/00000000-0000-0000-0000-000000000000", headers=auth)
    assert response.status_code == 404
