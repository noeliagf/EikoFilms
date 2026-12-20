"""Provider parsing against recorded-shape responses. respx intercepts httpx: no network."""

from datetime import date

import httpx
import pytest
import respx

from app.catalog.base import CatalogError
from app.catalog.igdb import IgdbProvider
from app.catalog.tmdb import TmdbProvider
from app.models import TitleType

TMDB = "https://api.themoviedb.org/3"


@respx.mock
async def test_tmdb_search_movie() -> None:
    respx.get(f"{TMDB}/genre/movie/list").respond(
        json={"genres": [{"id": 878, "name": "Science Fiction"}, {"id": 12, "name": "Adventure"}]}
    )
    search = respx.get(f"{TMDB}/search/movie").respond(
        json={
            "results": [
                {
                    "id": 438631,
                    "title": "Dune",
                    "original_title": "Dune",
                    "overview": "Paul Atreides...",
                    "release_date": "2021-09-15",
                    "poster_path": "/d5NXSklXo0qyIYkgV94XAgMIckC.jpg",
                    "genre_ids": [878, 12, 999],
                    "vote_average": 7.832,
                    "vote_count": 13250,
                }
            ]
        }
    )
    async with httpx.AsyncClient() as http:
        provider = TmdbProvider(http, "token")
        [item] = await provider.search("dune", TitleType.MOVIE, 10)
        await provider.search("dune", TitleType.MOVIE, 10)  # genre list is cached

    assert search.calls[0].request.headers["Authorization"] == "Bearer token"
    assert respx.calls.call_count == 3  # 1 genre list + 2 searches
    assert item.external_id == "438631"
    assert item.release_date == date(2021, 9, 15)
    assert item.genres == ["Science Fiction", "Adventure"]
    assert item.poster_url == "https://image.tmdb.org/t/p/w500/d5NXSklXo0qyIYkgV94XAgMIckC.jpg"
    assert (item.public_rating, item.rating_count) == (7.8, 13250)
    assert not item.complete


@respx.mock
async def test_tmdb_series_details() -> None:
    respx.get(f"{TMDB}/tv/1399").respond(
        json={
            "id": 1399,
            "name": "Game of Thrones",
            "first_air_date": "2011-04-17",
            "genres": [{"id": 18, "name": "Drama"}],
            "episode_run_time": [60],
            "created_by": [{"name": "David Benioff"}, {"name": "D. B. Weiss"}],
            "number_of_seasons": 8,
            "number_of_episodes": 73,
            "status": "Ended",
            "poster_path": None,
            # Nobody voted yet: TMDB says 0.0, which must not read as a terrible rating.
            "vote_average": 0.0,
            "vote_count": 0,
        }
    )
    async with httpx.AsyncClient() as http:
        item = await TmdbProvider(http, "token").get_details("1399", TitleType.SERIES)

    assert item.title == "Game of Thrones"
    assert item.runtime_minutes == 60
    assert item.creators == ["David Benioff", "D. B. Weiss"]
    assert item.details["number_of_seasons"] == 8
    assert item.poster_url is None
    assert item.public_rating is None and item.rating_count == 0
    assert item.complete


async def test_tmdb_without_token_raises() -> None:
    async with httpx.AsyncClient() as http:
        with pytest.raises(CatalogError):
            await TmdbProvider(http, "").search("dune", TitleType.MOVIE, 10)


@respx.mock
async def test_tmdb_http_error_becomes_catalog_error() -> None:
    respx.get(f"{TMDB}/genre/movie/list").respond(status_code=401)
    respx.get(f"{TMDB}/search/movie").respond(status_code=401)
    async with httpx.AsyncClient() as http:
        with pytest.raises(CatalogError):
            await TmdbProvider(http, "bad").search("dune", TitleType.MOVIE, 10)


@respx.mock
async def test_igdb_search_reuses_token_and_escapes_query() -> None:
    token = respx.post("https://id.twitch.tv/oauth2/token").respond(
        json={"access_token": "app-token", "expires_in": 5_000_000, "token_type": "bearer"}
    )
    games = respx.post("https://api.igdb.com/v4/games").respond(
        json=[
            {
                "id": 7346,
                "name": "The Legend of Zelda: Breath of the Wild",
                "summary": "Step into a world...",
                "first_release_date": 1488499200,
                "genres": [{"id": 31, "name": "Adventure"}],
                "platforms": [{"id": 130, "name": "Nintendo Switch"}],
                "cover": {"id": 1, "image_id": "co3p2d"},
                "game_modes": [{"id": 1, "name": "Single player"}],
                "involved_companies": [
                    {"developer": True, "company": {"name": "Nintendo EPD"}},
                    {"developer": False, "company": {"name": "Nintendo"}},
                ],
                "total_rating": 94.36,
                "total_rating_count": 2105,
            }
        ]
    )
    async with httpx.AsyncClient() as http:
        provider = IgdbProvider(http, "client-id", "secret")
        [item] = await provider.search('zelda "botw"', TitleType.GAME, 5)
        await provider.search("zelda", TitleType.GAME, 5)

    assert token.call_count == 1  # token cached between calls
    request = games.calls[0].request
    assert request.headers["Client-ID"] == "client-id"
    assert request.headers["Authorization"] == "Bearer app-token"
    assert b'search "zelda \\"botw\\""' in request.content
    assert b"game_type = (0,2,4,8,9,10,11)" in request.content
    assert item.release_date == date(2017, 3, 3)
    assert item.creators == ["Nintendo EPD"]
    assert item.platforms == ["Nintendo Switch"]
    assert item.poster_url.endswith("/t_cover_big/co3p2d.jpg")
    assert item.details == {"game_modes": ["Single player"]}
    assert (item.public_rating, item.rating_count) == (9.4, 2105)  # 0-100 -> 0-10
    assert b"total_rating, total_rating_count" in request.content
    assert item.complete


async def test_igdb_without_credentials_raises() -> None:
    async with httpx.AsyncClient() as http:
        with pytest.raises(CatalogError):
            await IgdbProvider(http, "", "").search("zelda", TitleType.GAME, 5)


async def test_igdb_rejects_non_numeric_id() -> None:
    async with httpx.AsyncClient() as http:
        with pytest.raises(CatalogError):
            await IgdbProvider(http, "id", "secret").get_details("1; fields *", TitleType.GAME)


@respx.mock
async def test_igdb_ranks_exact_match_then_popularity() -> None:
    respx.post("https://id.twitch.tv/oauth2/token").respond(
        json={"access_token": "t", "expires_in": 5_000_000}
    )
    respx.post("https://api.igdb.com/v4/games").respond(
        json=[
            {"id": 1, "name": "Hollow Knight Randomizer"},
            {"id": 2, "name": "Hollow Knight: Silksong", "total_rating_count": 543},
            {"id": 3, "name": "Hollow Knight", "total_rating_count": 2310},
            {"id": 4, "name": "Hollow Knight Silksong"},
        ]
    )
    async with httpx.AsyncClient() as http:
        items = await IgdbProvider(http, "id", "secret").search("hollow knight", TitleType.GAME, 3)
    assert [i.external_id for i in items] == ["3", "2", "1"]


@respx.mock
async def test_tmdb_series_runtime_falls_back_to_last_episode() -> None:
    respx.get(f"{TMDB}/tv/90228").respond(
        json={
            "id": 90228,
            "name": "Dune: Prophecy",
            "episode_run_time": [],
            "last_episode_to_air": {"runtime": 62},
        }
    )
    async with httpx.AsyncClient() as http:
        item = await TmdbProvider(http, "token").get_details("90228", TitleType.SERIES)
    assert item.runtime_minutes == 62


@respx.mock
async def test_tmdb_popular_alternates_popular_and_top_rated() -> None:
    respx.get(f"{TMDB}/genre/tv/list").respond(json={"genres": [{"id": 18, "name": "Drama"}]})
    popular = respx.get(f"{TMDB}/tv/popular").respond(
        json={"results": [{"id": 1, "name": "New Show", "genre_ids": [18]}]}
    )
    top_rated = respx.get(f"{TMDB}/tv/top_rated").respond(
        json={"results": [{"id": 2, "name": "Classic Show", "genre_ids": []}]}
    )
    async with httpx.AsyncClient() as http:
        provider = TmdbProvider(http, "token")
        [first] = await provider.popular(TitleType.SERIES, 1)
        [second] = await provider.popular(TitleType.SERIES, 2)
        await provider.popular(TitleType.SERIES, 3)

    assert (first.title, first.genres) == ("New Show", ["Drama"])
    assert second.title == "Classic Show"
    assert [c.request.url.params["page"] for c in popular.calls] == ["1", "2"]
    assert top_rated.calls[0].request.url.params["page"] == "1"


@respx.mock
async def test_igdb_popular_sorts_by_rating_count_and_pages() -> None:
    respx.post("https://id.twitch.tv/oauth2/token").respond(
        json={"access_token": "t", "expires_in": 5_000_000, "token_type": "bearer"}
    )
    games = respx.post("https://api.igdb.com/v4/games").respond(json=[{"id": 1, "name": "Hit"}])
    async with httpx.AsyncClient() as http:
        [item] = await IgdbProvider(http, "id", "secret").popular(TitleType.GAME, 3)

    body = games.calls[0].request.content
    assert b"sort total_rating_count desc" in body
    assert b"limit 50; offset 100;" in body
    assert b"game_type = (0,2,4,8,9,10,11)" in body
    assert item.title == "Hit"
