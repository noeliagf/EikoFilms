"""The user's diary: what they watched or played, when, and what they thought."""

import uuid
from datetime import date

from sqlalchemy import Date, cast, delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models import DiaryEntry, EntryStatus, Title, TitleType, WatchlistItem
from app.schemas.diary import EntryCreate, EntryUpdate
from app.services.errors import InvalidInputError, NotFoundError


async def create_entry(session: AsyncSession, user_id: uuid.UUID, data: EntryCreate) -> DiaryEntry:
    if await session.get(Title, data.title_id) is None:
        raise NotFoundError("Title not found")
    entry = DiaryEntry(user_id=user_id, **data.model_dump())
    session.add(entry)
    # Once you start or finish something, it no longer belongs in your watchlist.
    if entry.status is not EntryStatus.DROPPED:
        await session.execute(
            delete(WatchlistItem).where(
                WatchlistItem.user_id == user_id, WatchlistItem.title_id == data.title_id
            )
        )
    await session.commit()
    return await get_entry(session, user_id, entry.id)


async def get_entry(session: AsyncSession, user_id: uuid.UUID, entry_id: uuid.UUID) -> DiaryEntry:
    entry = await session.scalar(
        select(DiaryEntry)
        .options(selectinload(DiaryEntry.title))
        .where(DiaryEntry.id == entry_id, DiaryEntry.user_id == user_id)
        .execution_options(populate_existing=True)
    )
    if entry is None:  # also when it belongs to someone else: don't reveal it exists
        raise NotFoundError("Entry not found")
    return entry


async def list_entries(
    session: AsyncSession,
    user_id: uuid.UUID,
    *,
    type: TitleType | None = None,
    status: EntryStatus | None = None,
    limit: int = 50,
    offset: int = 0,
) -> tuple[list[DiaryEntry], int]:
    filters = [DiaryEntry.user_id == user_id]
    if status:
        filters.append(DiaryEntry.status == status)
    if type:
        filters.append(Title.type == type)
    base = select(DiaryEntry).join(DiaryEntry.title).where(*filters)

    total = await session.scalar(select(func.count()).select_from(base.subquery()))
    # Most recent first: finish date, else start date, else when it was logged.
    activity_date = func.coalesce(
        DiaryEntry.finished_on, DiaryEntry.started_on, cast(DiaryEntry.created_at, Date)
    )
    entries = await session.scalars(
        base.options(selectinload(DiaryEntry.title))
        # The id breaks ties (entries logged in one transaction share created_at): without it
        # the order changes between queries, and pages can repeat or skip entries.
        .order_by(activity_date.desc(), DiaryEntry.created_at.desc(), DiaryEntry.id.desc())
        .limit(limit)
        .offset(offset)
    )
    return list(entries), total or 0


async def update_entry(
    session: AsyncSession, user_id: uuid.UUID, entry_id: uuid.UUID, data: EntryUpdate
) -> DiaryEntry:
    entry = await get_entry(session, user_id, entry_id)
    changes = data.model_dump(exclude_unset=True)
    if changes.get("status", entry.status) is None:
        raise InvalidInputError("status cannot be null")
    for field, value in changes.items():
        setattr(entry, field, value)
    _check_dates(entry.started_on, entry.finished_on)
    await session.commit()
    return await get_entry(session, user_id, entry_id)


async def delete_entry(session: AsyncSession, user_id: uuid.UUID, entry_id: uuid.UUID) -> None:
    entry = await get_entry(session, user_id, entry_id)
    await session.delete(entry)
    await session.commit()


def _check_dates(started_on: date | None, finished_on: date | None) -> None:
    if started_on and finished_on and finished_on < started_on:
        raise InvalidInputError("finished_on cannot be before started_on")
