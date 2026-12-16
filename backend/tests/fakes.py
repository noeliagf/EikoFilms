"""In-memory catalog so API tests never call TMDB or IGDB."""

from datetime import date

from app.catalog.base import CatalogError, CatalogItem
from app.catalog.registry import Catalog
from app.models import CatalogSource, TitleType


def item(external_id: str, type: TitleType, title: str, **extra) -> CatalogItem:
    source = CatalogSource.IGDB if type is TitleType.GAME else CatalogSource.TMDB
    return CatalogItem(source=source, external_id=external_id, type=type, title=title, **extra)


class FakeProvider:
    def __init__(self, source: CatalogSource, types: set[TitleType], items: list[CatalogItem]):
        self.source = source
        self.types = frozenset(types)
        self.items = items
        self.details: dict[str, CatalogItem] = {}
        self.fail = False
        self.detail_calls = 0

    async def search(self, query: str, type: TitleType, limit: int) -> list[CatalogItem]:
        if self.fail:
            raise CatalogError("provider down")
        q = query.lower()
        return [i for i in self.items if i.type is type and q in i.title.lower()][:limit]

    async def get_details(self, external_id: str, type: TitleType) -> CatalogItem:
        self.detail_calls += 1
        if self.fail:
            raise CatalogError("provider down")
        return self.details[external_id]


def build_fake_catalog() -> tuple[Catalog, FakeProvider, FakeProvider]:
    tmdb = FakeProvider(
        CatalogSource.TMDB,
        {TitleType.MOVIE, TitleType.SERIES},
        [
            item(
                "438631",
                TitleType.MOVIE,
                "Dune",
                genres=["Science Fiction"],
                release_date=date(2021, 9, 15),
            ),
            item("90228", TitleType.SERIES, "Dune: Prophecy", genres=["Drama"]),
            item("157336", TitleType.MOVIE, "Interstellar", genres=["Science Fiction", "Drama"]),
        ],
    )
    tmdb.details["438631"] = item(
        "438631",
        TitleType.MOVIE,
        "Dune",
        genres=["Science Fiction", "Adventure"],
        creators=["Denis Villeneuve"],
        runtime_minutes=155,
        release_date=date(2021, 9, 15),
        complete=True,
    )
    igdb = FakeProvider(
        CatalogSource.IGDB,
        {TitleType.GAME},
        [
            item(
                "1234",
                TitleType.GAME,
                "Dune: Awakening",
                genres=["RPG"],
                platforms=["PC"],
                complete=True,
            ),
            item(
                "7346",
                TitleType.GAME,
                "The Legend of Zelda: Breath of the Wild",
                genres=["Adventure"],
                platforms=["Nintendo Switch"],
                complete=True,
            ),
        ],
    )
    return Catalog([tmdb, igdb]), tmdb, igdb
