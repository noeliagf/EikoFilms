"""The home screen and "more like this": recommendations without an LLM.

Similar titles are the nearest neighbours of a title's embedding (the same vectors as semantic
search), so they cost nothing to compute and need no API key.
"""

import uuid
from dataclasses import dataclass

from sqlalchemy import Select, desc, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import DiaryEntry, EntryStatus, Title, TitleType, WatchlistItem

SECTION_SIZE = 15
LOVED_RATING = 8  # out of 10: a title counts as "loved" from here
MAX_BECAUSE_SECTIONS = 2
# Recommend titles enough people rated: the long tail is full of obscure namesakes.
MIN_VOTES = 20

_PLURALS = {TitleType.MOVIE: "movies", TitleType.SERIES: "series", TitleType.GAME: "games"}


@dataclass
class Section:
    key: str
    title: str
    titles: list[Title]


def _owned(user_id: uuid.UUID):
    """Ids of titles the user already logged or saved."""
    logged = select(DiaryEntry.title_id).where(DiaryEntry.user_id == user_id)
    saved = select(WatchlistItem.title_id).where(WatchlistItem.user_id == user_id)
    return logged.union(saved)


def _with_poster(stmt: Select) -> Select:
    # Carousels show posters: a title without one would be a grey box.
    return stmt.where(Title.poster_url.is_not(None))


async def similar_titles(
    session: AsyncSession,
    title_id: uuid.UUID,
    limit: int = SECTION_SIZE,
    exclude_owned_by: uuid.UUID | None = None,
) -> list[Title]:
    """Titles of the same type whose description means something close to this one's."""
    source = (
        await session.execute(select(Title.type, Title.embedding).where(Title.id == title_id))
    ).first()
    if source is None or source.embedding is None:
        return []
    stmt = _with_poster(
        select(Title)
        .where(
            Title.id != title_id,
            Title.type == source.type,
            Title.embedding.is_not(None),
            Title.rating_count >= MIN_VOTES,
        )
        .order_by(Title.embedding.cosine_distance(source.embedding), Title.id)
        .limit(limit)
    )
    if exclude_owned_by:
        stmt = stmt.where(Title.id.not_in(_owned(exclude_owned_by)))
    return list(await session.scalars(stmt))


# Genre lists rank by a weighted rating (the IMDb top-250 formula): each title's rating is
# pulled towards the genre's average by GENRE_PRIOR_VOTES imaginary votes, so a 9.5 with 25
# votes doesn't outrank a 9.0 with 20,000.
GENRE_PRIOR_VOTES = 200


async def by_genre(
    session: AsyncSession,
    genre: str,
    type: TitleType | None = None,
    limit: int = 30,
    offset: int = 0,
) -> list[Title]:
    """The best-rated well-known titles of a genre, as the catalog names it ("Role-playing
    (RPG)", "Science Fiction"). Titles the user already has are included: this is browsing."""
    filters = [
        Title.genres.contains([genre]),
        Title.public_rating.is_not(None),
        Title.rating_count >= MIN_VOTES,
        # Lists show posters. Filtered here, not with _with_poster, so the mean below is
        # taken over exactly the titles that can be listed.
        Title.poster_url.is_not(None),
    ]
    if type is not None:
        filters.append(Title.type == type)
    mean = select(func.avg(Title.public_rating)).where(*filters).scalar_subquery()
    votes = Title.rating_count
    weighted = (votes * Title.public_rating + GENRE_PRIOR_VOTES * mean) / (
        votes + GENRE_PRIOR_VOTES
    )
    stmt = (
        select(Title)
        .where(*filters)
        .order_by(desc(weighted), desc(votes), Title.id)
        .offset(offset)
        .limit(limit)
    )
    return list(await session.scalars(stmt))


async def popular(
    session: AsyncSession, type: TitleType, user_id: uuid.UUID, limit: int = SECTION_SIZE
) -> list[Title]:
    """The most voted titles of a type, minus what the user already has."""
    stmt = _with_poster(
        select(Title)
        .where(
            Title.type == type,
            Title.rating_count.is_not(None),
            Title.id.not_in(_owned(user_id)),
        )
        .order_by(desc(Title.rating_count), Title.id)
        .limit(limit)
    )
    return list(await session.scalars(stmt))


async def home(session: AsyncSession, user_id: uuid.UUID) -> list[Section]:
    sections: list[Section] = []

    in_progress = await session.scalars(
        select(Title)
        .join(DiaryEntry, DiaryEntry.title_id == Title.id)
        .where(DiaryEntry.user_id == user_id, DiaryEntry.status == EntryStatus.IN_PROGRESS)
        .order_by(desc(DiaryEntry.updated_at))
        .limit(SECTION_SIZE)
    )
    sections.append(Section("continue", "Continue", list(in_progress)))

    up_next = await session.scalars(
        select(Title)
        .join(WatchlistItem, WatchlistItem.title_id == Title.id)
        .where(WatchlistItem.user_id == user_id)
        .order_by(desc(WatchlistItem.priority), WatchlistItem.added_at)
        .limit(SECTION_SIZE)
    )
    sections.append(Section("watchlist", "Up next", list(up_next)))

    # The most recently finished titles the user loved, one of each type at most.
    loved = await session.scalars(
        select(Title)
        .join(DiaryEntry, DiaryEntry.title_id == Title.id)
        .where(DiaryEntry.user_id == user_id, DiaryEntry.rating >= LOVED_RATING)
        .order_by(
            desc(func.coalesce(DiaryEntry.finished_on, func.date(DiaryEntry.created_at))),
            desc(DiaryEntry.created_at),
        )
    )
    seen_types: set[TitleType] = set()
    for title in loved:
        if title.type in seen_types:
            continue
        seen_types.add(title.type)
        similar = await similar_titles(session, title.id, exclude_owned_by=user_id)
        sections.append(Section(f"because:{title.id}", f"Because you loved {title.title}", similar))
        if len(seen_types) == MAX_BECAUSE_SECTIONS:
            break

    for type in TitleType:
        sections.append(
            Section(
                f"popular:{type.value}",
                f"Popular {_PLURALS[type]}",
                await popular(session, type, user_id),
            )
        )

    return [s for s in sections if s.titles]
