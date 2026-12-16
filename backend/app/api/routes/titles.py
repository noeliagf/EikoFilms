import uuid
from typing import Annotated

from fastapi import APIRouter, Query

from app.api.deps import CatalogDep, CurrentUser, SessionDep
from app.models import TitleType
from app.schemas.title import TitleRead
from app.services import catalog as catalog_service

router = APIRouter(prefix="/titles", tags=["titles"])


@router.get("/search")
async def search_titles(
    session: SessionDep,
    catalog: CatalogDep,
    _: CurrentUser,
    q: Annotated[str, Query(min_length=1, max_length=200, description="Text to search")],
    type: Annotated[TitleType | None, Query(description="Omit to search everything")] = None,
    limit: Annotated[int, Query(ge=1, le=20)] = 10,
) -> list[TitleRead]:
    """Search TMDB (movies, series) and IGDB (games). Results are cached locally."""
    titles = await catalog_service.search_titles(session, catalog, q.strip(), type, limit)
    return [TitleRead.model_validate(t) for t in titles]


@router.get("/{title_id}")
async def get_title(
    title_id: uuid.UUID, session: SessionDep, catalog: CatalogDep, _: CurrentUser
) -> TitleRead:
    """Full details. The first request fetches them from the provider; later ones use the cache."""
    title = await catalog_service.get_title(session, catalog, title_id)
    return TitleRead.model_validate(title)
