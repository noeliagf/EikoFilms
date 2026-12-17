"""Keep every cached title's embedding in sync with its text and the configured model."""

import hashlib
import logging
import uuid
from collections.abc import Sequence

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.embeddings import Embedder
from app.models import Title, TitleType

logger = logging.getLogger(__name__)

_TYPE_WORDS = {
    TitleType.MOVIE: "Movie",
    TitleType.SERIES: "TV series",
    TitleType.GAME: "Video game",
}


def embedding_text(title: Title) -> str:
    """The description that gets embedded: what a person would say the title is about."""
    parts = [f"{title.title} ({_TYPE_WORDS[title.type]}"]
    if title.year:
        parts[0] += f", {title.year}"
    parts[0] += ")."
    if title.genres:
        parts.append(f"Genres: {', '.join(title.genres)}.")
    if title.creators:
        parts.append(f"By {', '.join(title.creators)}.")
    if title.overview:
        parts.append(title.overview)
    return " ".join(parts)


def embedding_hash(title: Title, model_name: str) -> str:
    return hashlib.sha256(f"{model_name}\n{embedding_text(title)}".encode()).hexdigest()


async def embed_titles(session: AsyncSession, embedder: Embedder, titles: Sequence[Title]) -> int:
    """Embed the titles whose text or model changed since their last embedding.

    Returns how many were embedded. Commits the session.
    """
    stale = [t for t in titles if t.embedding_hash != embedding_hash(t, embedder.model_name)]
    if not stale:
        return 0
    vectors = await embedder.embed_documents([embedding_text(t) for t in stale])
    for title, vector in zip(stale, vectors, strict=True):
        title.embedding = vector
        title.embedding_hash = embedding_hash(title, embedder.model_name)
    await session.commit()
    return len(stale)


async def embed_all(session: AsyncSession, embedder: Embedder, batch_size: int = 64) -> int:
    """Backfill: walk every title in batches and embed the stale ones."""
    total = 0
    last_id: uuid.UUID | None = None
    while True:
        query = select(Title).order_by(Title.id).limit(batch_size)
        if last_id is not None:
            query = query.where(Title.id > last_id)
        batch = list(await session.scalars(query))
        if not batch:
            return total
        last_id = batch[-1].id
        total += await embed_titles(session, embedder, batch)


async def embed_titles_in_background(
    session_factory: async_sessionmaker[AsyncSession],
    embedder: Embedder,
    title_ids: Sequence[uuid.UUID],
) -> None:
    """Run after a response is sent, so searching never waits for the model."""
    try:
        async with session_factory() as session:
            titles = await session.scalars(select(Title).where(Title.id.in_(title_ids)))
            count = await embed_titles(session, embedder, list(titles))
            if count:
                logger.info("Embedded %d titles", count)
    except Exception:  # a failed embedding must never break anything: the backfill retries
        logger.exception("Embedding %d titles failed", len(title_ids))
