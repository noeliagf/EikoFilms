"""Aggregates over the user's diary, computed in SQL."""

import uuid

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import DiaryEntry, EntryStatus, Title, TitleType
from app.schemas.stats import GenreCount, StatsRead, TypeStats
from app.services import watchlist as watchlist_service


def _count(status: EntryStatus):
    return func.count().filter(DiaryEntry.status == status)


async def get_stats(session: AsyncSession, user_id: uuid.UUID) -> StatsRead:
    mine = DiaryEntry.user_id == user_id

    rows = await session.execute(
        select(
            Title.type,
            _count(EntryStatus.COMPLETED),
            _count(EntryStatus.IN_PROGRESS),
            _count(EntryStatus.DROPPED),
            func.avg(DiaryEntry.rating),
            func.coalesce(func.sum(DiaryEntry.hours_played), 0),
        )
        .join(DiaryEntry.title)
        .where(mine)
        .group_by(Title.type)
    )
    found = {
        row[0]: TypeStats(
            type=row[0],
            completed=row[1],
            in_progress=row[2],
            dropped=row[3],
            average_rating=round(float(row[4]), 2) if row[4] is not None else None,
            hours_played=float(row[5]),
        )
        for row in rows
    }
    empty = dict(completed=0, in_progress=0, dropped=0, average_rating=None, hours_played=0)
    by_type = [found.get(t) or TypeStats(type=t, **empty) for t in TitleType]

    movie_minutes = await session.scalar(
        select(func.coalesce(func.sum(Title.runtime_minutes), 0))
        .join(DiaryEntry.title)
        .where(mine, DiaryEntry.status == EntryStatus.COMPLETED, Title.type == TitleType.MOVIE)
    )

    genre = func.unnest(Title.genres).label("genre")
    genre_rows = (
        select(genre)
        .select_from(DiaryEntry)
        .join(DiaryEntry.title)
        .where(mine, DiaryEntry.status == EntryStatus.COMPLETED)
        .subquery()
    )
    top_genres = await session.execute(
        select(genre_rows.c.genre, func.count().label("n"))
        .group_by(genre_rows.c.genre)
        .order_by(func.count().desc(), genre_rows.c.genre)
        .limit(5)
    )

    return StatsRead(
        by_type=by_type,
        movie_minutes_watched=movie_minutes or 0,
        top_genres=[GenreCount(genre=g, count=n) for g, n in top_genres],
        watchlist_size=await watchlist_service.count_items(session, user_id),
    )
