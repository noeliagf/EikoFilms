"""The home screen sections and "more like this" (nearest embeddings, no LLM)."""

import uuid

import pytest

from app.models import TitleType
from app.services.catalog import upsert_titles
from app.services.embeddings import embed_all
from app.services.recommendations import MIN_VOTES
from tests.fakes import item

POSTER = "https://image.example/p.jpg"
M, S, G = TitleType.MOVIE, TitleType.SERIES, TitleType.GAME

HOME_CATALOG = [
    # (id, type, title, overview, votes, poster)
    ("1", M, "Arrival", "aliens linguist first contact language", 1000, POSTER),
    ("2", M, "Contact", "first contact aliens radio signal scientist", 500, POSTER),
    ("3", M, "Interstellar", "astronauts wormhole space travel", 900, POSTER),
    ("4", M, "Obscure Aliens", "aliens first contact language linguist", MIN_VOTES - 1, POSTER),
    ("5", M, "Posterless Contact", "aliens first contact language", 800, None),
    ("6", M, "Cars", "racing cars rivalry", 2000, POSTER),
    ("13", M, "Language Lessons", "language linguist teacher", 300, POSTER),
    ("7", S, "Severance", "office workers memories split", 1500, POSTER),
    ("8", S, "The Bear", "chef kitchen restaurant family", 800, POSTER),
    ("12", S, "Split Office", "office workers memories", 300, POSTER),
    ("9", G, "Hades", "roguelike dungeon gods underworld escape", 1800, POSTER),
    ("10", G, "Dead Cells", "roguelike dungeon action castle escape", 700, POSTER),
    ("11", G, "Stardew Valley", "farming village relaxing life", 1900, POSTER),
]


@pytest.fixture
async def catalog(session_factory, embedder) -> dict[str, str]:
    async with session_factory() as session:
        saved = await upsert_titles(
            session,
            [
                item(i, t, name, overview=text, rating_count=votes, poster_url=poster)
                for i, t, name, text, votes, poster in HOME_CATALOG
            ],
        )
        await embed_all(session, embedder)
        return {t.title: str(t.id) for t in saved}


async def similar(client, auth, title_id: str, **params) -> list[str]:
    response = await client.get(f"/titles/{title_id}/similar", params=params, headers=auth)
    assert response.status_code == 200, response.text
    return [t["title"] for t in response.json()]


async def test_similar_titles(client, auth, catalog):
    found = await similar(client, auth, catalog["Arrival"])

    # Closest meaning first: Contact shares three words, Language Lessons two.
    assert found[:2] == ["Contact", "Language Lessons"]
    # Same type only, never itself, and never a grey box or an obscure namesake.
    assert set(found) == {"Contact", "Language Lessons", "Interstellar", "Cars"}
    assert await similar(client, auth, catalog["Arrival"], limit=1) == ["Contact"]
    assert await similar(client, auth, catalog["Hades"], limit=1) == ["Dead Cells"]


async def test_similar_without_embedding_or_title_is_empty(client, auth, catalog, session_factory):
    async with session_factory() as session:
        [fresh] = await upsert_titles(session, [item("99", M, "Fresh", rating_count=100)])

    assert await similar(client, auth, str(fresh.id)) == []
    assert await similar(client, auth, str(uuid.uuid4())) == []


async def home(client, auth) -> dict[str, list[str]]:
    response = await client.get("/home", headers=auth)
    assert response.status_code == 200, response.text
    return {s["title"]: [t["title"] for t in s["titles"]] for s in response.json()["sections"]}


async def test_home_for_a_new_user_is_popular_titles(client, auth, catalog):
    sections = await home(client, auth)

    assert list(sections) == ["Popular movies", "Popular series", "Popular games"]
    # Most voted first; titles without a poster are left out.
    assert sections["Popular movies"] == [
        "Cars",
        "Arrival",
        "Interstellar",
        "Contact",
        "Language Lessons",
        "Obscure Aliens",
    ]
    assert sections["Popular games"] == ["Stardew Valley", "Hades", "Dead Cells"]


async def log(client, auth, title_id: str, **entry) -> None:
    response = await client.post("/entries", json={"title_id": title_id, **entry}, headers=auth)
    assert response.status_code == 201, response.text


async def save(client, auth, title_id: str, priority: int) -> None:
    response = await client.post(
        "/watchlist", json={"title_id": title_id, "priority": priority}, headers=auth
    )
    assert response.status_code == 201, response.text


async def test_home_sections(client, auth, other_auth, catalog):
    await log(client, auth, catalog["The Bear"], status="in_progress")
    await log(client, auth, catalog["Interstellar"], rating=10, finished_on="2026-10-15")
    await log(client, auth, catalog["Arrival"], rating=9, finished_on="2026-11-01")
    await log(client, auth, catalog["Hades"], rating=8, finished_on="2026-10-01")
    await log(client, auth, catalog["Severance"], rating=9, finished_on="2025-05-01")
    await log(client, auth, catalog["Stardew Valley"], rating=7, finished_on="2026-12-01")
    await save(client, auth, catalog["Obscure Aliens"], priority=0)
    await save(client, auth, catalog["Contact"], priority=5)
    # Someone else's diary changes nothing here.
    await log(client, other_auth, catalog["Dead Cells"], status="in_progress")

    sections = await home(client, auth)

    assert list(sections) == [
        "Continue",
        "Up next",
        # The latest loved title of each type, two at most: Stardew (7) isn't loved,
        # Interstellar is a second movie, Severance would be a third section.
        "Because you loved Arrival",
        "Because you loved Hades",
        "Popular movies",
        "Popular series",
        "Popular games",
    ]
    assert sections["Continue"] == ["The Bear"]
    assert sections["Up next"] == ["Contact", "Obscure Aliens"]  # higher priority first
    # Nothing the user already logged or saved is recommended.
    assert sections["Because you loved Arrival"] == ["Language Lessons", "Cars"]
    assert sections["Because you loved Hades"] == ["Dead Cells"]
    assert sections["Popular movies"] == ["Cars", "Language Lessons"]
    assert sections["Popular games"] == ["Dead Cells"]


async def test_home_requires_login(client):
    assert (await client.get("/home")).status_code == 401
