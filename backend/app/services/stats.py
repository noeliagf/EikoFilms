"""Aggregates over the user's diary, computed in SQL."""

import uuid
from datetime import date

from sqlalchemy import Date, cast, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import DiaryEntry, EntryStatus, Title, TitleType
from app.schemas.stats import GenreCount, MonthCount, RatingCount, StatsRead, TypeStats
from app.services import watchlist as watchlist_service


def _count(status: EntryStatus):
    return func.count().filter(DiaryEntry.status == status)


async def get_stats(
    session: AsyncSession, user_id: uuid.UUID, today: date | None = None
) -> StatsRead:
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

    ratings = dict(
        (
            await session.execute(
                select(DiaryEntry.rating, func.count())
                .where(mine, DiaryEntry.rating.is_not(None))
                .group_by(DiaryEntry.rating)
            )
        ).all()
    )

    return StatsRead(
        by_type=by_type,
        movie_minutes_watched=movie_minutes or 0,
        top_genres=[GenreCount(genre=g, count=n) for g, n in top_genres],
        watchlist_size=await watchlist_service.count_items(session, user_id),
        rating_distribution=[RatingCount(rating=r, count=ratings.get(r, 0)) for r in range(1, 11)],
        completed_by_month=await _completed_by_month(session, user_id, today or date.today()),
    )


def _months_back(today: date, n: int) -> list[date]:
    """First day of this month and the n-1 before it, oldest first."""
    months = []
    year, month = today.year, today.month
    for _ in range(n):
        months.append(date(year, month, 1))
        year, month = (year - 1, 12) if month == 1 else (year, month - 1)
    return months[::-1]


async def _completed_by_month(
    session: AsyncSession, user_id: uuid.UUID, today: date
) -> list[MonthCount]:
    months = _months_back(today, 12)
    # No finish date: count it when it was logged.
    finished = func.coalesce(DiaryEntry.finished_on, cast(DiaryEntry.created_at, Date))
    month = func.date_trunc("month", finished).cast(Date).label("month")
    rows = await session.execute(
        select(month, Title.type, func.count())
        .join(DiaryEntry.title)
        .where(
            DiaryEntry.user_id == user_id,
            DiaryEntry.status == EntryStatus.COMPLETED,
            finished >= months[0],
            finished <= today,
        )
        .group_by(month, Title.type)
    )
    counts: dict[tuple[date, TitleType], int] = {(m, t): n for m, t, n in rows}
    return [
        MonthCount(
            month=m.strftime("%Y-%m"),
            movie=counts.get((m, TitleType.MOVIE), 0),
            series=counts.get((m, TitleType.SERIES), 0),
            game=counts.get((m, TitleType.GAME), 0),
        )
        for m in months
    ]
