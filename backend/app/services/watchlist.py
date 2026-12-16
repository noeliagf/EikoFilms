"""Titles the user wants to watch or play."""

import uuid

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models import Title, TitleType, WatchlistItem
from app.schemas.watchlist import WatchlistAdd, WatchlistUpdate
from app.services.errors import ConflictError, InvalidInputError, NotFoundError


async def list_items(
    session: AsyncSession, user_id: uuid.UUID, type: TitleType | None = None
) -> list[WatchlistItem]:
    query = (
        select(WatchlistItem)
        .join(WatchlistItem.title)
        .options(selectinload(WatchlistItem.title))
        .where(WatchlistItem.user_id == user_id)
        .order_by(WatchlistItem.priority.desc(), WatchlistItem.added_at)
    )
    if type:
        query = query.where(Title.type == type)
    return list(await session.scalars(query))


async def add_item(session: AsyncSession, user_id: uuid.UUID, data: WatchlistAdd) -> WatchlistItem:
    if await session.get(Title, data.title_id) is None:
        raise NotFoundError("Title not found")
    if await session.get(WatchlistItem, (user_id, data.title_id)) is not None:
        raise ConflictError("Title is already in the watchlist")
    session.add(WatchlistItem(user_id=user_id, **data.model_dump()))
    await session.commit()
    return await get_item(session, user_id, data.title_id)


async def get_item(session: AsyncSession, user_id: uuid.UUID, title_id: uuid.UUID) -> WatchlistItem:
    item = await session.scalar(
        select(WatchlistItem)
        .options(selectinload(WatchlistItem.title))
        .where(WatchlistItem.user_id == user_id, WatchlistItem.title_id == title_id)
        .execution_options(populate_existing=True)
    )
    if item is None:
        raise NotFoundError("Title is not in the watchlist")
    return item


async def update_item(
    session: AsyncSession, user_id: uuid.UUID, title_id: uuid.UUID, data: WatchlistUpdate
) -> WatchlistItem:
    item = await get_item(session, user_id, title_id)
    changes = data.model_dump(exclude_unset=True)
    if "priority" in changes and changes["priority"] is None:
        raise InvalidInputError("priority cannot be null")
    for field, value in changes.items():
        setattr(item, field, value)
    await session.commit()
    return await get_item(session, user_id, title_id)


async def remove_item(session: AsyncSession, user_id: uuid.UUID, title_id: uuid.UUID) -> None:
    item = await get_item(session, user_id, title_id)
    await session.delete(item)
    await session.commit()


async def count_items(session: AsyncSession, user_id: uuid.UUID) -> int:
    count = await session.scalar(
        select(func.count()).select_from(WatchlistItem).where(WatchlistItem.user_id == user_id)
    )
    return count or 0
