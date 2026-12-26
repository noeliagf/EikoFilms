import uuid
from typing import Annotated

from fastapi import APIRouter, BackgroundTasks, Query

from app.api.deps import CatalogDep, CurrentUser, EmbedderDep, SessionDep, SessionFactoryDep
from app.models import TitleType
from app.schemas.title import DiscoverResult, TitleRead
from app.services import catalog as catalog_service
from app.services import recommendations
from app.services import search as search_service
from app.services.embeddings import embed_titles_in_background
from app.services.search import SearchMode

router = APIRouter(prefix="/titles", tags=["titles"])


@router.get("/search")
async def search_titles(
    session: SessionDep,
    catalog: CatalogDep,
    embedder: EmbedderDep,
    session_factory: SessionFactoryDep,
    background: BackgroundTasks,
    _: CurrentUser,
    q: Annotated[str, Query(min_length=1, max_length=200, description="Text to search")],
    type: Annotated[TitleType | None, Query(description="Omit to search everything")] = None,
    limit: Annotated[int, Query(ge=1, le=20)] = 10,
) -> list[TitleRead]:
    """Search TMDB (movies, series) and IGDB (games). Results are cached locally."""
    titles = await catalog_service.search_titles(session, catalog, q.strip(), type, limit)
    # New titles become findable by /titles/discover once embedded, after the response.
    background.add_task(
        embed_titles_in_background, session_factory, embedder, [t.id for t in titles]
    )
    return [TitleRead.model_validate(t) for t in titles]


@router.get("/discover")
async def discover_titles(
    session: SessionDep,
    embedder: EmbedderDep,
    _: CurrentUser,
    q: Annotated[
        str,
        Query(
            min_length=1,
            max_length=300,
            description="What you're looking for, by name or description: \"space opera with "
            'giant worms", "juego de granjas relajante"',
        ),
    ],
    type: Annotated[TitleType | None, Query(description="Omit to search everything")] = None,
    mode: Annotated[SearchMode, Query(description="hybrid combines both methods")] = (
        SearchMode.HYBRID
    ),
    limit: Annotated[int, Query(ge=1, le=50)] = 10,
) -> list[DiscoverResult]:
    """Search titles already in the local catalog by meaning and by keywords.

    Unlike /titles/search it never calls TMDB or IGDB: it ranks what the catalog holds.
    """
    hits = await search_service.discover(session, embedder, q.strip(), type, mode, limit)
    return [
        DiscoverResult(
            title=TitleRead.model_validate(h.title), score=h.score, matched_by=h.matched_by
        )
        for h in hits
    ]


@router.get("/by-genre")
async def titles_by_genre(
    session: SessionDep,
    _: CurrentUser,
    genre: Annotated[
        str,
        Query(
            min_length=1,
            max_length=100,
            description='A genre exactly as titles list it: "Role-playing (RPG)", "Drama"',
        ),
    ],
    type: Annotated[TitleType | None, Query(description="Omit to list every type")] = None,
    limit: Annotated[int, Query(ge=1, le=50)] = 30,
    offset: Annotated[int, Query(ge=0, le=1000)] = 0,
) -> list[TitleRead]:
    """The best-rated well-known titles of a genre in the local catalog, best first."""
    titles = await recommendations.by_genre(session, genre, type, limit, offset)
    return [TitleRead.model_validate(t) for t in titles]


@router.get("/{title_id}")
async def get_title(
    title_id: uuid.UUID,
    session: SessionDep,
    catalog: CatalogDep,
    embedder: EmbedderDep,
    session_factory: SessionFactoryDep,
    background: BackgroundTasks,
    _: CurrentUser,
) -> TitleRead:
    """Full details. The first request fetches them from the provider; later ones use the cache."""
    title = await catalog_service.get_title(session, catalog, title_id)
    # Details add creators and full genres: re-embed if the description changed.
    background.add_task(embed_titles_in_background, session_factory, embedder, [title.id])
    return TitleRead.model_validate(title)


@router.get("/{title_id}/similar")
async def similar_titles(
    title_id: uuid.UUID,
    session: SessionDep,
    _: CurrentUser,
    limit: Annotated[int, Query(ge=1, le=30)] = 12,
) -> list[TitleRead]:
    """Titles of the same type with a similar description (nearest embeddings). Empty until
    the title is embedded, which happens shortly after it first enters the catalog."""
    titles = await recommendations.similar_titles(session, title_id, limit)
    return [TitleRead.model_validate(t) for t in titles]
