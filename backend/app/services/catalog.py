"""Search the external catalogs and keep a local copy of every title we see."""

import asyncio
import logging
import uuid
from datetime import UTC, datetime
from itertools import chain, zip_longest

from sqlalchemy import func
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.catalog.base import CatalogError, CatalogItem
from app.catalog.registry import Catalog
from app.models import Title, TitleType
from app.services.errors import NotFoundError

logger = logging.getLogger(__name__)

# Fields a search result is allowed to overwrite. Detail-only fields (runtime, creators...)
# are only written by a complete item, so a later search never erases them.
_SEARCH_FIELDS = (
    "title",
    "original_title",
    "overview",
    "release_date",
    "poster_url",
    "genres",
    "public_rating",
    "rating_count",
)


async def search_titles(
    session: AsyncSession, catalog: Catalog, query: str, type: TitleType | None, limit: int
) -> list[Title]:
    types = [type] if type else list(TitleType)
    results = await asyncio.gather(
        *(catalog.provider_for(t).search(query, t, limit) for t in types),
        return_exceptions=True,
    )
    batches: list[list[CatalogItem]] = []
    errors: list[CatalogError] = []
    for result in results:
        if isinstance(result, CatalogError):
            errors.append(result)
        elif isinstance(result, BaseException):
            raise result
        else:
            batches.append(result)
    if errors and not batches:
        raise errors[0]
    for error in errors:  # partial failure: return what we have
        logger.warning("Catalog search partially failed: %s", error)

    # Round-robin across types so "dune" shows the movie, the series and the game near the top.
    items = [i for i in chain.from_iterable(zip_longest(*batches)) if i is not None][:limit]
    return await upsert_titles(session, items)


async def get_title(session: AsyncSession, catalog: Catalog, title_id: uuid.UUID) -> Title:
    title = await session.get(Title, title_id)
    if title is None:
        raise NotFoundError("Title not found")
    if title.details_synced_at is None:
        try:
            item = await catalog.provider_for(title.type).get_details(title.external_id, title.type)
        except CatalogError as exc:  # serve the cached copy rather than failing
            logger.warning("Could not fetch details for %s: %s", title_id, exc)
            return title
        [title] = await upsert_titles(session, [item])
    return title


async def upsert_titles(session: AsyncSession, items: list[CatalogItem]) -> list[Title]:
    """INSERT ... ON CONFLICT DO UPDATE, keyed by (source, external_id). Keeps input order."""
    unique = {(i.source, i.external_id): i for i in items}
    by_key: dict[tuple[str, str], Title] = {}
    now = datetime.now(UTC)
    for complete in (True, False):
        group = [i for i in unique.values() if i.complete is complete]
        if not group:
            continue
        rows = [
            i.model_dump(exclude={"complete"}) | {"details_synced_at": now if complete else None}
            for i in group
        ]
        stmt = insert(Title).values(rows)
        columns = [c for c in rows[0] if c not in ("source", "external_id")]
        if not complete:
            columns = list(_SEARCH_FIELDS)
        stmt = stmt.on_conflict_do_update(
            index_elements=[Title.source, Title.external_id],
            set_={c: stmt.excluded[c] for c in columns} | {"updated_at": func.now()},
        ).returning(Title)
        result = await session.scalars(stmt, execution_options={"populate_existing": True})
        for title in result:
            by_key[(title.source, title.external_id)] = title
    await session.commit()
    return [by_key[key] for key in unique]
