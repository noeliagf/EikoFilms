"""Create a demo account with a filled-in diary and watchlist, for screenshots and demos.

    uv run python scripts/seed_demo_user.py

Uses titles already in the local catalog (run seed_catalog.py first). Running it again
resets that account's diary and watchlist to the same content.
"""

import asyncio
from datetime import date

from sqlalchemy import delete, select

from app.db.session import SessionLocal
from app.models import DiaryEntry, EntryStatus, Title, TitleType, User, WatchlistItem
from app.services.auth import register_user

EMAIL = "screens@eikofilms.dev"
PASSWORD = "eikofilms-demo"

DIARY = [
    # (title, type, status, rating, finished_on, hours, review)
    (
        "Dune: Part Two",
        TitleType.MOVIE,
        EntryStatus.COMPLETED,
        9,
        date(2026, 11, 28),
        None,
        "The sandworm ride alone is worth it.",
    ),
    (
        "Arrival",
        TitleType.MOVIE,
        EntryStatus.COMPLETED,
        10,
        date(2026, 11, 14),
        None,
        "Quiet, clever and moving.",
    ),
    ("Spirited Away", TitleType.MOVIE, EntryStatus.COMPLETED, 9, date(2026, 10, 30), None, None),
    ("Parasite", TitleType.MOVIE, EntryStatus.COMPLETED, 8, date(2026, 10, 2), None, None),
    (
        "Severance",
        TitleType.SERIES,
        EntryStatus.IN_PROGRESS,
        None,
        None,
        None,
        "Season 2, episode 4. No spoilers!",
    ),
    ("Arcane", TitleType.SERIES, EntryStatus.COMPLETED, 10, date(2026, 9, 20), None, None),
    ("Breaking Bad", TitleType.SERIES, EntryStatus.DROPPED, 6, None, None, "Too tense for me."),
    (
        "Hades",
        TitleType.GAME,
        EntryStatus.COMPLETED,
        10,
        date(2026, 12, 6),
        62.5,
        "One more run... at 2 a.m.",
    ),
    ("Stardew Valley", TitleType.GAME, EntryStatus.IN_PROGRESS, None, None, 34.0, None),
    ("Hollow Knight", TitleType.GAME, EntryStatus.COMPLETED, 9, date(2026, 8, 15), 41.0, None),
]
WATCHLIST = [
    ("Interstellar", TitleType.MOVIE, 3, "Rewatch on the big TV"),
    ("The Last of Us", TitleType.SERIES, 2, None),
    ("Celeste", TitleType.GAME, 1, "Everyone says it's great"),
    ("Blade Runner 2049", TitleType.MOVIE, 0, None),
]


async def find(session, name: str, type: TitleType) -> Title:
    title = await session.scalar(
        select(Title)
        .where(Title.title == name, Title.type == type)
        .order_by(Title.rating_count.desc().nulls_last(), Title.created_at)
        .limit(1)
    )
    if title is None:
        raise SystemExit(f"{name} ({type.value}) is not in the catalog: run seed_catalog.py first")
    return title


async def main() -> None:
    async with SessionLocal() as session:
        user = await session.scalar(select(User).where(User.email == EMAIL))
        if user is None:
            user = await register_user(session, EMAIL, PASSWORD)
        await session.execute(delete(DiaryEntry).where(DiaryEntry.user_id == user.id))
        await session.execute(delete(WatchlistItem).where(WatchlistItem.user_id == user.id))
        for name, type, status, rating, finished, hours, review in DIARY:
            title = await find(session, name, type)
            session.add(
                DiaryEntry(
                    user_id=user.id,
                    title_id=title.id,
                    status=status,
                    rating=rating,
                    finished_on=finished,
                    hours_played=hours,
                    review=review,
                )
            )
        for name, type, priority, note in WATCHLIST:
            title = await find(session, name, type)
            session.add(
                WatchlistItem(user_id=user.id, title_id=title.id, priority=priority, note=note)
            )
        await session.commit()
    print(f"{EMAIL}: {len(DIARY)} diary entries, {len(WATCHLIST)} on the watchlist")


if __name__ == "__main__":
    asyncio.run(main())
