import uuid
from typing import Annotated

from fastapi import APIRouter, Query, status

from app.api.deps import CurrentUser, SessionDep
from app.models import EntryStatus, TitleType
from app.schemas.common import Page
from app.schemas.diary import EntryCreate, EntryRead, EntryUpdate
from app.services import diary as diary_service

router = APIRouter(prefix="/entries", tags=["diary"])


@router.get("")
async def list_entries(
    session: SessionDep,
    user: CurrentUser,
    type: TitleType | None = None,
    status: EntryStatus | None = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> Page[EntryRead]:
    """Your diary, most recent first."""
    entries, total = await diary_service.list_entries(
        session, user.id, type=type, status=status, limit=limit, offset=offset
    )
    return Page(
        items=[EntryRead.model_validate(e) for e in entries],
        total=total,
        limit=limit,
        offset=offset,
    )


@router.post("", status_code=status.HTTP_201_CREATED)
async def create_entry(body: EntryCreate, session: SessionDep, user: CurrentUser) -> EntryRead:
    """Log a movie, series or game. Removes it from your watchlist unless status is dropped."""
    entry = await diary_service.create_entry(session, user.id, body)
    return EntryRead.model_validate(entry)


@router.get("/{entry_id}")
async def get_entry(entry_id: uuid.UUID, session: SessionDep, user: CurrentUser) -> EntryRead:
    return EntryRead.model_validate(await diary_service.get_entry(session, user.id, entry_id))


@router.patch("/{entry_id}")
async def update_entry(
    entry_id: uuid.UUID, body: EntryUpdate, session: SessionDep, user: CurrentUser
) -> EntryRead:
    entry = await diary_service.update_entry(session, user.id, entry_id, body)
    return EntryRead.model_validate(entry)


@router.delete("/{entry_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_entry(entry_id: uuid.UUID, session: SessionDep, user: CurrentUser) -> None:
    await diary_service.delete_entry(session, user.id, entry_id)
