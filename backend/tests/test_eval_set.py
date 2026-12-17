"""The search evaluation set and its metrics."""

import uuid
from datetime import date

from app.models import TitleType
from app.services.catalog import upsert_titles
from scripts.eval_search import recall_at, reciprocal_rank
from scripts.search_eval_set import Target, find_target, load_queries, normalize
from tests.fakes import item


def test_the_eval_set_is_well_formed():
    queries = load_queries()
    assert len(queries) >= 40
    assert {q.kind for q in queries} == {"name", "description", "spanish"}
    assert len({q.query for q in queries}) == len(queries)  # no duplicates
    for q in queries:
        assert q.query.strip() and q.expected
        for t in q.expected:
            assert isinstance(t.type, TitleType) and 1900 < t.year <= date.today().year


def test_metrics():
    a, b, c = uuid.uuid4(), uuid.uuid4(), uuid.uuid4()
    assert reciprocal_rank([a, b, c], {b}) == 0.5
    assert reciprocal_rank([a, b, c], {c, b}) == 0.5  # first relevant one counts
    assert reciprocal_rank([a], {b}) == 0.0
    assert recall_at([a, b, c], {b, c}, 2) == 0.5
    assert recall_at([a, b, c], {b, c}, 3) == 1.0
    assert recall_at([], {a}, 10) == 0.0


def test_normalize():
    assert normalize("Harry Potter and the Philosopher’s Stone") == normalize(
        "harry potter and the philosophers stone"
    )
    assert normalize("Pokémon: Red") == "pokemon red"


async def test_find_target_matches_type_name_and_year(session_factory):
    async with session_factory() as session:
        await upsert_titles(
            session,
            [
                item("1", TitleType.MOVIE, "Dune", release_date=date(2021, 9, 15)),
                item("2", TitleType.MOVIE, "Dune", release_date=date(1984, 12, 14)),
                item("3", TitleType.GAME, "Dune", release_date=date(2021, 1, 1)),
            ],
        )
        found = await find_target(session, Target(TitleType.MOVIE, "dune", 2020))
        assert found.external_id == "1"  # within a year, right type
        assert await find_target(session, Target(TitleType.MOVIE, "Dune", 2000)) is None
