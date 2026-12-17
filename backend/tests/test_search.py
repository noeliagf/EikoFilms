"""Phase 3: embeddings and hybrid search (/titles/discover), with the fake bag-of-words model."""

import uuid

import pytest
from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.models import Title, TitleType
from app.services.catalog import upsert_titles
from app.services.embeddings import embed_all, embed_titles, embedding_text
from app.services.search import SearchMethod, reciprocal_rank_fusion
from tests.conftest import find_title
from tests.fakes import FakeEmbedder, item

CATALOG = [
    item(
        "1",
        TitleType.MOVIE,
        "The Martian",
        overview="An astronaut is stranded on Mars and must grow potatoes to survive.",
        genres=["Science Fiction"],
    ),
    item(
        "2",
        TitleType.MOVIE,
        "Arrival",
        overview="A linguist works to communicate with aliens who land across the world.",
        genres=["Science Fiction", "Drama"],
    ),
    item(
        "3",
        TitleType.SERIES,
        "The Bear",
        overview="A young chef returns to Chicago to run his family's sandwich shop.",
        genres=["Comedy", "Drama"],
    ),
    item(
        "4",
        TitleType.GAME,
        "Stardew Valley",
        overview="Inherit your grandfather's farm, grow crops and befriend the villagers.",
        genres=["Simulator", "Role-playing (RPG)"],
    ),
]


@pytest.fixture
async def catalog(session_factory: async_sessionmaker[AsyncSession], embedder: FakeEmbedder):
    async with session_factory() as session:
        titles = await upsert_titles(session, CATALOG)
        await embed_all(session, embedder)
        return {t.title: t.id for t in titles}


async def discover(client: AsyncClient, auth, q: str, **params) -> list[dict]:
    response = await client.get("/titles/discover", params={"q": q, **params}, headers=auth)
    assert response.status_code == 200, response.text
    return response.json()


def names(results: list[dict]) -> list[str]:
    return [r["title"]["title"] for r in results]


# --- Reciprocal Rank Fusion --------------------------------------------------------------


def test_rrf_rewards_titles_found_by_both_methods():
    a, b, c = uuid.uuid4(), uuid.uuid4(), uuid.uuid4()
    fused = reciprocal_rank_fusion({SearchMethod.KEYWORD: [a, b], SearchMethod.SEMANTIC: [c, b]})

    assert [i for i, _, _ in fused][0] == b  # second in both beats first in one
    by_id = {i: (score, methods) for i, score, methods in fused}
    assert by_id[b][0] == pytest.approx(2 / 62)
    assert by_id[a][0] == pytest.approx(1 / 61)
    assert by_id[b][1] == [SearchMethod.KEYWORD, SearchMethod.SEMANTIC]
    assert by_id[c][1] == [SearchMethod.SEMANTIC]


def test_rrf_of_nothing_is_empty():
    assert reciprocal_rank_fusion({SearchMethod.KEYWORD: [], SearchMethod.SEMANTIC: []}) == []


# --- Embeddings ---------------------------------------------------------------------------


async def test_embedding_text_describes_the_title(session_factory):
    async with session_factory() as session:
        [title] = await upsert_titles(session, [CATALOG[3]])
    text = embedding_text(title)
    assert text.startswith("Stardew Valley (Video game).")
    assert "Genres: Simulator, Role-playing (RPG)." in text
    assert "grandfather's farm" in text


async def test_only_stale_titles_are_embedded(session_factory, embedder: FakeEmbedder):
    async with session_factory() as session:
        titles = await upsert_titles(session, CATALOG)
        assert await embed_titles(session, embedder, titles) == 4
        assert await embed_titles(session, embedder, titles) == 0  # nothing changed

        titles[0].overview = "A botanist is left behind on Mars."
        assert await embed_titles(session, embedder, titles) == 1  # text changed

        embedder.model_name = "another-model"
        assert await embed_titles(session, embedder, titles) == 4  # model changed


async def test_searching_the_catalog_embeds_new_titles(client, auth, session_factory):
    response = await client.get("/titles/search", params={"q": "dune"}, headers=auth)
    assert response.status_code == 200

    async with session_factory() as session:
        hashes = (await session.scalars(select(Title.embedding_hash))).all()
    assert hashes and all(hashes)


async def test_an_embedding_failure_does_not_break_search(client, auth, embedder):
    async def broken(texts):
        raise RuntimeError("model crashed")

    embedder.embed_documents = broken
    response = await client.get("/titles/search", params={"q": "dune"}, headers=auth)
    assert response.status_code == 200


# --- /titles/discover ---------------------------------------------------------------------


async def test_keyword_mode_finds_names(client, auth, catalog):
    results = await discover(client, auth, "martian", mode="keyword")
    assert names(results) == ["The Martian"]
    assert results[0]["matched_by"] == ["keyword"]


async def test_keyword_mode_stems_words(client, auth, catalog):
    # "communicating" and "communicate" share the English stem.
    assert names(await discover(client, auth, "communicating aliens", mode="keyword")) == [
        "Arrival"
    ]


async def test_semantic_mode_finds_descriptions(client, auth, catalog, embedder):
    results = await discover(client, auth, "stranded astronaut potatoes", mode="semantic")
    assert names(results)[0] == "The Martian"
    assert results[0]["matched_by"] == ["semantic"]
    assert embedder.queries == ["stranded astronaut potatoes"]


async def test_keyword_mode_never_runs_the_model(client, auth, catalog, embedder):
    await discover(client, auth, "martian", mode="keyword")
    assert embedder.queries == []


async def test_hybrid_ranks_titles_found_by_both_first(client, auth, catalog):
    results = await discover(client, auth, "farm crops villagers")
    assert names(results)[0] == "Stardew Valley"
    assert results[0]["matched_by"] == ["keyword", "semantic"]
    scores = [r["score"] for r in results]
    assert scores == sorted(scores, reverse=True)


async def test_type_filter(client, auth, catalog):
    results = await discover(client, auth, "drama", type="series")
    assert {r["title"]["type"] for r in results} == {"series"}


async def test_limit(client, auth, catalog):
    assert len(await discover(client, auth, "the", mode="semantic", limit=2)) == 2


async def test_titles_without_embedding_are_still_found_by_keywords(client, auth, session_factory):
    async with session_factory() as session:
        await upsert_titles(session, CATALOG[:1])  # never embedded
    results = await discover(client, auth, "martian")
    assert names(results) == ["The Martian"]
    assert results[0]["matched_by"] == ["keyword"]


async def test_empty_catalog_returns_nothing(client, auth):
    assert await discover(client, auth, "anything") == []


async def test_discover_requires_login(client):
    response = await client.get("/titles/discover", params={"q": "mars"})
    assert response.status_code == 401


@pytest.mark.parametrize(
    "params", [{"q": ""}, {"q": "x" * 301}, {"q": "mars", "mode": "magic"}, {"q": "a", "limit": 0}]
)
async def test_discover_validates_input(client, auth, params):
    response = await client.get("/titles/discover", params=params, headers=auth)
    assert response.status_code == 422


async def test_discover_is_not_mistaken_for_a_title_id(client, auth):
    # /titles/{title_id} is declared after /titles/discover: the literal path must win.
    response = await client.get("/titles/discover", params={"q": "x"}, headers=auth)
    assert response.status_code == 200


# --- Edge cases ---------------------------------------------------------------------------


async def test_backfill_walks_every_batch(session_factory, embedder: FakeEmbedder):
    async with session_factory() as session:
        await upsert_titles(session, CATALOG)
        assert await embed_all(session, embedder, batch_size=3) == 4
        assert await embed_all(session, embedder, batch_size=3) == 0
    assert embedder.documents_embedded == 4


async def test_details_reembed_the_title(client, auth, session_factory, tmdb):
    dune = await find_title(client, auth, "dune", "movie")
    async with session_factory() as session:
        before = await session.scalar(
            select(Title.embedding_hash).where(Title.id == uuid.UUID(dune["id"]))
        )

    # The details add a director and a genre: the description changes.
    response = await client.get(f"/titles/{dune['id']}", headers=auth)
    assert response.status_code == 200

    async with session_factory() as session:
        title = await session.get(Title, uuid.UUID(dune["id"]))
        assert title.embedding_hash != before
        assert "By Denis Villeneuve." in embedding_text(title)


@pytest.mark.parametrize(
    "q",
    [
        '"the martian" -arrival',  # web search syntax: phrase and exclusion
        "mars OR chicago",
        "& | ! : * ( ) ' \\",  # tsquery operators must not reach PostgreSQL raw
        "the of and",  # only stop words: the keyword search has nothing to look for
        "🚀🪐",
        "astronauta en marte",
    ],
)
async def test_odd_queries_never_fail(client, auth, catalog, q):
    for mode in ("hybrid", "keyword", "semantic"):
        await discover(client, auth, q, mode=mode)  # asserts 200


async def test_web_search_syntax_excludes_words(client, auth, catalog):
    results = await discover(client, auth, "aliens or chef -chicago", mode="keyword")
    assert names(results) == ["Arrival"]


async def test_query_is_trimmed(client, auth, catalog, embedder):
    await discover(client, auth, "   mars  ", mode="semantic")
    assert embedder.queries == ["mars"]


async def test_type_filter_applies_to_both_methods(client, auth, catalog):
    for mode in ("keyword", "semantic", "hybrid"):
        results = await discover(client, auth, "drama chicago aliens", type="movie", mode=mode)
        assert {r["title"]["type"] for r in results} <= {"movie"}, mode


async def test_results_carry_the_full_title(client, auth, catalog):
    [first, *_] = await discover(client, auth, "stardew valley")
    title = first["title"]
    assert title["id"] == str(catalog["Stardew Valley"])
    assert title["genres"] == ["Simulator", "Role-playing (RPG)"]
    assert 0 < first["score"] <= 2 / 61


async def test_keyword_type_filter(client, auth, catalog):
    # "grow" is in The Martian (movie) and Stardew Valley (game) overviews.
    assert set(names(await discover(client, auth, "grow", mode="keyword"))) == {
        "The Martian",
        "Stardew Valley",
    }
    assert names(await discover(client, auth, "grow", mode="keyword", type="game")) == [
        "Stardew Valley"
    ]


async def test_semantic_type_filter(client, auth, catalog):
    results = await discover(client, auth, "grow", mode="semantic", type="series")
    assert names(results) == ["The Bear"]


async def test_keyword_ranks_title_matches_above_overview_matches(
    client, auth, catalog, session_factory
):
    async with session_factory() as session:
        await upsert_titles(session, [item("9", TitleType.MOVIE, "Mars Express")])
    # "Mars" is in The Martian's overview (weight B) but in Mars Express's title (weight A).
    assert names(await discover(client, auth, "mars", mode="keyword")) == [
        "Mars Express",
        "The Martian",
    ]
