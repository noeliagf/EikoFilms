"""Browsing a genre: GET /titles/by-genre, ranked by weighted rating."""

import pytest

from app.models import TitleType
from app.services.catalog import upsert_titles
from app.services.recommendations import MIN_VOTES
from tests.fakes import item

POSTER = "https://image.example/p.jpg"
M, S, G = TitleType.MOVIE, TitleType.SERIES, TitleType.GAME
RPG = "Role-playing (RPG)"

GENRE_CATALOG = [
    # (id, type, title, genres, rating, votes, poster)
    ("1", G, "Elden Ring", [RPG, "Adventure"], 9.0, 20000, POSTER),
    ("2", G, "Tiny Gem", [RPG], 9.6, 25, POSTER),  # few votes: pulled to the mean
    ("3", G, "Solid RPG", [RPG], 8.6, 5000, POSTER),
    ("4", G, "Weak RPG", [RPG], 6.0, 3000, POSTER),
    ("5", G, "Hades", ["Hack and slash/Beat 'em up", "Indie"], 9.2, 9000, POSTER),
    ("6", G, "Unknown RPG", [RPG], 9.9, MIN_VOTES - 1, POSTER),
    ("7", G, "Posterless RPG", [RPG], 9.5, 8000, None),
    ("8", G, "Unrated RPG", [RPG], None, 8000, POSTER),
    ("9", M, "Arrival", ["Drama", "Science Fiction"], 7.6, 18000, POSTER),
    ("10", S, "Severance", ["Drama", "Mystery"], 8.4, 2000, POSTER),
    ("11", M, "Role-playing (RPG) The Movie", ["Comedy"], 7.0, 500, POSTER),
]


@pytest.fixture
async def catalog(session_factory) -> dict[str, str]:
    async with session_factory() as session:
        saved = await upsert_titles(
            session,
            [
                item(
                    i,
                    t,
                    name,
                    genres=genres,
                    public_rating=rating,
                    rating_count=votes,
                    poster_url=poster,
                )
                for i, t, name, genres, rating, votes, poster in GENRE_CATALOG
            ],
        )
        return {t.title: str(t.id) for t in saved}


async def by_genre(client, auth, genre: str, **params) -> list[str]:
    response = await client.get("/titles/by-genre", params={"genre": genre, **params}, headers=auth)
    assert response.status_code == 200, response.text
    return [t["title"] for t in response.json()]


async def test_best_of_a_genre_first_with_few_votes_pulled_down(client, auth, catalog):
    # Tiny Gem has the highest rating but only 25 votes: it ranks below well-known ones.
    assert await by_genre(client, auth, RPG) == ["Elden Ring", "Solid RPG", "Tiny Gem", "Weak RPG"]


async def test_leaves_out_obscure_posterless_and_unrated_titles(client, auth, catalog):
    found = await by_genre(client, auth, RPG)
    assert not {"Unknown RPG", "Posterless RPG", "Unrated RPG"} & set(found)


async def test_matches_the_genre_not_the_name(client, auth, catalog):
    assert "Role-playing (RPG) The Movie" not in await by_genre(client, auth, RPG)
    assert await by_genre(client, auth, "Role-playing") == []  # whole genre names only
    assert await by_genre(client, auth, "Nonexistent") == []


async def test_filters_by_type(client, auth, catalog):
    assert await by_genre(client, auth, "Drama") == ["Severance", "Arrival"]
    assert await by_genre(client, auth, "Drama", type="movie") == ["Arrival"]
    assert await by_genre(client, auth, RPG, type="movie") == []


async def test_pages_do_not_overlap(client, auth, catalog):
    first = await by_genre(client, auth, RPG, limit=2)
    second = await by_genre(client, auth, RPG, limit=2, offset=2)
    assert first == ["Elden Ring", "Solid RPG"]
    assert second == ["Tiny Gem", "Weak RPG"]
    assert await by_genre(client, auth, RPG, limit=2, offset=4) == []


async def test_includes_titles_the_user_already_has(client, auth, catalog):
    response = await client.post(
        "/entries",
        json={"title_id": catalog["Elden Ring"], "status": "completed", "rating": 10},
        headers=auth,
    )
    assert response.status_code == 201, response.text
    assert (await by_genre(client, auth, RPG))[0] == "Elden Ring"


async def test_returns_full_titles(client, auth, catalog):
    response = await client.get("/titles/by-genre", params={"genre": RPG}, headers=auth)
    first = response.json()[0]
    assert first["id"] == catalog["Elden Ring"]
    assert first["genres"] == [RPG, "Adventure"]
    assert first["poster_url"] == POSTER


@pytest.mark.parametrize(
    "params",
    [
        {},
        {"genre": ""},
        {"genre": "x" * 101},
        {"genre": "Drama", "limit": 0},
        {"genre": "Drama", "limit": 51},
        {"genre": "Drama", "offset": -1},
        {"genre": "Drama", "type": "book"},
    ],
)
async def test_rejects_bad_parameters(client, auth, params):
    response = await client.get("/titles/by-genre", params=params, headers=auth)
    assert response.status_code == 422


async def test_requires_login(client, catalog):
    response = await client.get("/titles/by-genre", params={"genre": RPG})
    assert response.status_code == 401
