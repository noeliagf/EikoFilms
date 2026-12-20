"""What the assistant can look up. Every tool is read-only and scoped to the current user.

Each tool has a JSON schema (what Claude sees) and a handler (what runs here). Schemas are
`strict`: the API guarantees Claude's arguments match them, so handlers can trust the shape.

Strict schemas only accept part of JSON Schema: numeric and string limits (`minimum`,
`maxLength`...) are rejected with a 400. Ranges go in the descriptions and the handlers enforce
them. tests/test_assistant.py checks every schema against those rules.
"""

import uuid
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.embeddings import Embedder
from app.models import DiaryEntry, EntryStatus, Title, TitleType, WatchlistItem
from app.services import diary as diary_service
from app.services import search as search_service
from app.services import stats as stats_service
from app.services import watchlist as watchlist_service

_TYPES = [t.value for t in TitleType]
_STATUSES = [s.value for s in EntryStatus]


def _nullable(schema: dict[str, Any]) -> dict[str, Any]:
    """Strict schemas list every property as required; "optional" means it may be null."""
    return {"anyOf": [schema, {"type": "null"}]}


def _object(properties: dict[str, Any]) -> dict[str, Any]:
    return {
        "type": "object",
        "properties": properties,
        "required": list(properties),
        "additionalProperties": False,
    }


TOOL_SCHEMAS: list[dict[str, Any]] = [
    {
        "name": "get_my_diary",
        "description": (
            "The user's diary: movies and series they watched and games they played, most "
            "recent first, with their status, rating (1-10) and review. Use it to learn their "
            "taste before recommending, and to avoid recommending what they already logged."
        ),
        "strict": True,
        "input_schema": _object(
            {
                "type": _nullable({"type": "string", "enum": _TYPES}),
                "status": _nullable({"type": "string", "enum": _STATUSES}),
                "min_rating": _nullable(
                    {"type": "integer", "description": "Only entries rated at least this, 1-10"}
                ),
                "limit": {"type": "integer", "description": "How many entries, 1-50"},
            }
        ),
    },
    {
        "name": "get_my_stats",
        "description": (
            "Totals per type, average ratings, hours played, minutes of movies watched, "
            "top genres and watchlist size."
        ),
        "strict": True,
        "input_schema": _object({}),
    },
    {
        "name": "get_my_watchlist",
        "description": "Titles the user saved to watch or play later, highest priority first.",
        "strict": True,
        "input_schema": _object({"type": _nullable({"type": "string", "enum": _TYPES})}),
    },
    {
        "name": "search_catalog",
        "description": (
            "Search the catalog by meaning and keywords, e.g. 'slow-burn space mystery' or "
            "'cozy farming game'. Works in any language. Returns titles with their id, "
            "overview and whether the user already logged them or has them on the watchlist. "
            "Recommendations must come from these results."
        ),
        "strict": True,
        "input_schema": _object(
            {
                "query": {"type": "string", "description": "What to look for, 1-300 characters"},
                "type": _nullable({"type": "string", "enum": _TYPES}),
                "limit": {"type": "integer", "description": "How many results, 1-15"},
            }
        ),
    },
    {
        "name": "get_title",
        "description": "Full details of one catalog title by its id.",
        "strict": True,
        "input_schema": _object({"title_id": {"type": "string", "format": "uuid"}}),
    },
]


class ToolInputError(Exception):
    """The arguments don't make sense (e.g. an id that isn't a UUID). Claude sees the message."""


@dataclass
class ToolContext:
    session: AsyncSession
    embedder: Embedder
    user_id: uuid.UUID
    # Every title id a tool showed Claude in this request: recommendations must be among them.
    seen_title_ids: set[uuid.UUID] = field(default_factory=set)


def _title_brief(title: Title, ctx: ToolContext) -> dict[str, Any]:
    ctx.seen_title_ids.add(title.id)
    return {
        "title_id": str(title.id),
        "title": title.title,
        "type": title.type.value,
        "year": title.year,
        "genres": title.genres,
    }


def _bounded(value: int, low: int, high: int) -> int:
    """Limits Claude asks for are clamped rather than refused: a bigger page is not an error."""
    return max(low, min(high, value))


def _clip(text: str | None, limit: int) -> str | None:
    if text is None or len(text) <= limit:
        return text
    return text[: limit - 1].rstrip() + "…"


async def get_my_diary(ctx: ToolContext, type, status, min_rating, limit) -> dict[str, Any]:
    if min_rating is not None and not 1 <= min_rating <= 10:
        raise ToolInputError("min_rating must be between 1 and 10")
    limit = _bounded(limit, 1, 50)
    entries, total = await diary_service.list_entries(
        ctx.session,
        ctx.user_id,
        type=TitleType(type) if type else None,
        status=EntryStatus(status) if status else None,
        limit=200 if min_rating else limit,
    )
    if min_rating:
        entries = [e for e in entries if e.rating is not None and e.rating >= min_rating]
    return {
        "total_entries": total,
        "entries": [
            {
                **_title_brief(e.title, ctx),
                "status": e.status.value,
                "rating": e.rating,
                "review": _clip(e.review, 300),
                "finished_on": e.finished_on.isoformat() if e.finished_on else None,
                "hours_played": float(e.hours_played) if e.hours_played is not None else None,
            }
            for e in entries[:limit]
        ],
    }


async def get_my_stats(ctx: ToolContext) -> dict[str, Any]:
    stats = await stats_service.get_stats(ctx.session, ctx.user_id)
    return stats.model_dump(mode="json")


async def get_my_watchlist(ctx: ToolContext, type) -> dict[str, Any]:
    items = await watchlist_service.list_items(
        ctx.session, ctx.user_id, TitleType(type) if type else None
    )
    return {
        "items": [
            {**_title_brief(i.title, ctx), "priority": i.priority, "note": i.note} for i in items
        ]
    }


async def search_catalog(ctx: ToolContext, query, type, limit) -> dict[str, Any]:
    query = query.strip()[:300]
    if not query:
        raise ToolInputError("query must not be empty")
    limit = _bounded(limit, 1, 15)
    hits = await search_service.discover(
        ctx.session, ctx.embedder, query, TitleType(type) if type else None, limit=limit
    )
    ids = [h.title.id for h in hits]
    logged = set(
        await ctx.session.scalars(
            select(DiaryEntry.title_id).where(
                DiaryEntry.user_id == ctx.user_id, DiaryEntry.title_id.in_(ids)
            )
        )
    )
    saved = set(
        await ctx.session.scalars(
            select(WatchlistItem.title_id).where(
                WatchlistItem.user_id == ctx.user_id, WatchlistItem.title_id.in_(ids)
            )
        )
    )
    return {
        "results": [
            {
                **_title_brief(h.title, ctx),
                "overview": _clip(h.title.overview, 400),
                "already_logged": h.title.id in logged,
                "on_watchlist": h.title.id in saved,
            }
            for h in hits
        ]
    }


async def get_title(ctx: ToolContext, title_id) -> dict[str, Any]:
    try:
        parsed = uuid.UUID(title_id)
    except ValueError:
        raise ToolInputError(f"{title_id!r} is not a valid title id") from None
    title = await ctx.session.get(Title, parsed)
    if title is None:
        raise ToolInputError(f"No title with id {title_id}")
    return {
        **_title_brief(title, ctx),
        "original_title": title.original_title,
        "overview": title.overview,
        "creators": title.creators,
        "platforms": title.platforms,
        "runtime_minutes": title.runtime_minutes,
    }


HANDLERS: dict[str, Callable[..., Awaitable[dict[str, Any]]]] = {
    "get_my_diary": get_my_diary,
    "get_my_stats": get_my_stats,
    "get_my_watchlist": get_my_watchlist,
    "search_catalog": search_catalog,
    "get_title": get_title,
}
assert set(HANDLERS) == {t["name"] for t in TOOL_SCHEMAS}
