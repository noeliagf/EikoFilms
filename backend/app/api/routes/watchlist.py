import uuid

from fastapi import APIRouter, status

from app.api.deps import CurrentUser, SessionDep
from app.models import TitleType
from app.schemas.watchlist import WatchlistAdd, WatchlistItemRead, WatchlistUpdate
from app.services import watchlist as watchlist_service

router = APIRouter(prefix="/watchlist", tags=["watchlist"])


@router.get("")
async def list_watchlist(
    session: SessionDep, user: CurrentUser, type: TitleType | None = None
) -> list[WatchlistItemRead]:
    """Highest priority first, then oldest first."""
    items = await watchlist_service.list_items(session, user.id, type)
    return [WatchlistItemRead.model_validate(i) for i in items]


@router.post("", status_code=status.HTTP_201_CREATED)
async def add_to_watchlist(
    body: WatchlistAdd, session: SessionDep, user: CurrentUser
) -> WatchlistItemRead:
    item = await watchlist_service.add_item(session, user.id, body)
    return WatchlistItemRead.model_validate(item)


@router.patch("/{title_id}")
async def update_watchlist_item(
    title_id: uuid.UUID, body: WatchlistUpdate, session: SessionDep, user: CurrentUser
) -> WatchlistItemRead:
    item = await watchlist_service.update_item(session, user.id, title_id, body)
    return WatchlistItemRead.model_validate(item)


@router.delete("/{title_id}", status_code=status.HTTP_204_NO_CONTENT)
async def remove_from_watchlist(
    title_id: uuid.UUID, session: SessionDep, user: CurrentUser
) -> None:
    await watchlist_service.remove_item(session, user.id, title_id)
