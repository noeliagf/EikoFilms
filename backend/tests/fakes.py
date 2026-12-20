"""In-memory catalog so API tests never call TMDB or IGDB."""

import json
import math
import re
import zlib
from datetime import date
from types import SimpleNamespace

from app.catalog.base import CatalogError, CatalogItem
from app.catalog.registry import Catalog
from app.embeddings import EMBEDDING_DIM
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

    async def popular(self, type: TitleType, page: int) -> list[CatalogItem]:
        return [i for i in self.items if i.type is type] if page == 1 else []

    async def get_details(self, external_id: str, type: TitleType) -> CatalogItem:
        self.detail_calls += 1
        if self.fail:
            raise CatalogError("provider down")
        return self.details[external_id]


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


class FakeEmbedder:
    """Deterministic stand-in for the model: a bag of words hashed into the vector.

    Texts that share words end up close; unrelated ones far apart. Enough to test the
    search plumbing without downloading a model. Synonyms or Spanish don't match here:
    that's what the real-model evaluation (evals/search) measures.
    """

    model_name = "fake-bag-of-words"

    def __init__(self) -> None:
        self.documents_embedded = 0
        self.queries: list[str] = []

    @staticmethod
    def _vector(text: str) -> list[float]:
        vector = [0.0] * EMBEDDING_DIM
        for word in re.findall(r"[a-z0-9]+", text.lower()):
            if len(word) > 2:
                vector[zlib.crc32(word.encode()) % EMBEDDING_DIM] += 1.0
        norm = math.sqrt(sum(v * v for v in vector)) or 1.0
        return [v / norm for v in vector]

    async def embed_documents(self, texts) -> list[list[float]]:
        self.documents_embedded += len(texts)
        return [self._vector(t) for t in texts]

    async def embed_query(self, text: str) -> list[float]:
        self.queries.append(text)
        return self._vector(text)


class FakeClaude:
    """Stands in for AsyncAnthropic: replays a script of responses and records each request.

    A script step is a response, an exception to raise, or a function of the request that
    returns a response (to answer with ids taken from the tool results it was sent).
    """

    def __init__(self, *script) -> None:
        self.script = list(script)
        self.requests: list[dict] = []
        self.beta = SimpleNamespace(messages=SimpleNamespace(create=self._create))

    async def _create(self, **request):
        # Snapshot: the service keeps appending to the same messages list.
        self.requests.append({**request, "messages": list(request["messages"])})
        step = self.script.pop(0)
        if isinstance(step, BaseException):
            raise step
        return step(request) if callable(step) else step


def answer(reply: str, recommendations=(), stop_reason: str = "end_turn") -> SimpleNamespace:
    payload = {
        "reply": reply,
        "recommendations": [{"title_id": t, "reason": r} for t, r in recommendations],
    }
    return SimpleNamespace(
        stop_reason=stop_reason,
        content=[SimpleNamespace(type="text", text=json.dumps(payload))],
    )


def tool_calls(*calls: tuple[str, dict]) -> SimpleNamespace:
    blocks = [
        SimpleNamespace(type="tool_use", id=f"toolu_{i}", name=name, input=args)
        for i, (name, args) in enumerate(calls)
    ]
    return SimpleNamespace(stop_reason="tool_use", content=blocks)


def tool_results(request: dict) -> list[dict]:
    """The tool results the service sent in its last message, parsed."""
    return [json.loads(r["content"]) for r in request["messages"][-1]["content"]]
