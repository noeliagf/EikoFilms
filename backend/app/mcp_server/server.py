"""EikoFilms as an MCP server: any MCP client (Claude Code, Claude Desktop...) can read and
update the diary.

The read tools are the AI assistant's own handlers (app/assistant/tools.py), so both front-ends
answer the same way. Two write tools add to the diary and the watchlist; MCP clients ask the
person before running a tool that isn't marked read-only.

The server acts as one user, picked by email. It runs locally over stdio with the backend's
own database credentials, so it trusts whoever starts it, like the database itself does.
"""

import uuid
from collections.abc import Awaitable, Callable
from datetime import date
from typing import Annotated, Any, Literal

from mcp.server.mcpserver import MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from mcp_types import ToolAnnotations
from pydantic import Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.assistant import tools
from app.embeddings import Embedder
from app.models import User
from app.schemas.diary import EntryCreate
from app.schemas.watchlist import WatchlistAdd
from app.services import diary as diary_service
from app.services import watchlist as watchlist_service
from app.services.auth import normalize_email
from app.services.errors import DomainError

INSTRUCTIONS = """\
EikoFilms is the user's diary of movies, series and video games.
- Learn their taste from get_my_diary and get_my_stats before recommending anything.
- Recommend titles found with search_catalog, skipping those already logged or on the watchlist.
- log_entry and add_to_watchlist change the diary: use them only when the user asks to.
- Title ids come from search_catalog, get_my_diary or get_my_watchlist; never invent one.
"""

TitleType = Literal["movie", "series", "game"]
Status = Literal["completed", "in_progress", "dropped"]
TitleId = Annotated[str, Field(description="A title_id returned by another tool")]

READ_ONLY = ToolAnnotations(read_only_hint=True, open_world_hint=False)
# Additive: a new diary entry or watchlist item, nothing is overwritten or deleted.
WRITE = ToolAnnotations(
    read_only_hint=False, destructive_hint=False, idempotent_hint=False, open_world_hint=False
)


class UnknownUserError(Exception):
    pass


def build_server(
    session_factory: async_sessionmaker[AsyncSession], embedder: Embedder, user_email: str
) -> MCPServer:
    mcp = MCPServer(name="eikofilms", title="EikoFilms", instructions=INSTRUCTIONS, log_level=None)

    async def user_id(session: AsyncSession) -> uuid.UUID:
        found = await session.scalar(
            select(User.id).where(User.email == normalize_email(user_email))
        )
        if found is None:
            raise UnknownUserError(f"No EikoFilms user with email {user_email!r}")
        return found

    async def run(
        work: Callable[[tools.ToolContext], Awaitable[dict[str, Any]]],
    ) -> dict[str, Any]:
        """One database session per tool call; known failures reach the client as tool errors.

        Arguments need no checks here: the SDK validates them against the tool's schema
        (types, enums, ranges) before the tool runs."""
        async with session_factory() as session:
            try:
                ctx = tools.ToolContext(session, embedder, await user_id(session))
                return await work(ctx)
            except (tools.ToolInputError, UnknownUserError) as exc:
                raise ToolError(str(exc)) from exc
            except DomainError as exc:
                raise ToolError(exc.message) from exc

    def parse_id(title_id: str) -> uuid.UUID:
        try:
            return uuid.UUID(title_id)
        except ValueError:
            raise tools.ToolInputError(f"{title_id!r} is not a valid title id") from None

    # --- Read ------------------------------------------------------------------------------

    @mcp.tool(annotations=READ_ONLY)
    async def get_my_diary(
        type: TitleType | None = None,
        status: Status | None = None,
        min_rating: Annotated[int | None, Field(ge=1, le=10)] = None,
        limit: Annotated[int, Field(ge=1, le=50)] = 20,
    ) -> dict[str, Any]:
        """The user's diary: movies and series they watched and games they played, most
        recent first, with status, rating (1-10) and review."""
        return await run(lambda ctx: tools.get_my_diary(ctx, type, status, min_rating, limit))

    @mcp.tool(annotations=READ_ONLY)
    async def get_my_stats() -> dict[str, Any]:
        """Totals per type, average ratings, hours played, minutes of movies watched, top
        genres and watchlist size."""
        return await run(tools.get_my_stats)

    @mcp.tool(annotations=READ_ONLY)
    async def get_my_watchlist(type: TitleType | None = None) -> dict[str, Any]:
        """Titles the user saved to watch or play later, highest priority first."""
        return await run(lambda ctx: tools.get_my_watchlist(ctx, type))

    @mcp.tool(annotations=READ_ONLY)
    async def search_catalog(
        query: Annotated[str, Field(min_length=1, max_length=300)],
        type: TitleType | None = None,
        limit: Annotated[int, Field(ge=1, le=15)] = 8,
    ) -> dict[str, Any]:
        """Search the catalog by meaning and keywords, e.g. 'slow-burn space mystery' or
        'cozy farming game'. Works in any language. Each result says whether the user
        already logged it or has it on the watchlist."""
        return await run(lambda ctx: tools.search_catalog(ctx, query, type, limit))

    @mcp.tool(annotations=READ_ONLY)
    async def get_title(title_id: TitleId) -> dict[str, Any]:
        """Full details of one catalog title."""
        return await run(lambda ctx: tools.get_title(ctx, title_id))

    # --- Write -----------------------------------------------------------------------------

    @mcp.tool(annotations=WRITE)
    async def log_entry(
        title_id: TitleId,
        status: Status = "completed",
        rating: Annotated[int | None, Field(ge=1, le=10)] = None,
        review: Annotated[str | None, Field(max_length=10_000)] = None,
        finished_on: Annotated[date | None, Field(description="YYYY-MM-DD")] = None,
        hours_played: Annotated[float | None, Field(ge=0, le=99_999)] = None,
    ) -> dict[str, Any]:
        """Add a title to the user's diary. Starting or finishing it also takes it off the
        watchlist. Only when the user asks to log something."""

        async def work(ctx: tools.ToolContext) -> dict[str, Any]:
            data = EntryCreate(
                title_id=parse_id(title_id),
                status=status,
                rating=rating,
                review=review,
                finished_on=finished_on,
                hours_played=hours_played,
            )
            entry = await diary_service.create_entry(ctx.session, ctx.user_id, data)
            return {
                "entry_id": str(entry.id),
                **tools.title_brief(entry.title, ctx),
                "status": entry.status.value,
                "rating": entry.rating,
            }

        return await run(work)

    @mcp.tool(annotations=WRITE)
    async def add_to_watchlist(
        title_id: TitleId,
        priority: Annotated[int, Field(ge=-100, le=100, description="Higher shows first")] = 0,
        note: Annotated[str | None, Field(max_length=2_000)] = None,
    ) -> dict[str, Any]:
        """Save a title to watch or play later. Only when the user asks to."""

        async def work(ctx: tools.ToolContext) -> dict[str, Any]:
            data = WatchlistAdd(title_id=parse_id(title_id), priority=priority, note=note)
            item = await watchlist_service.add_item(ctx.session, ctx.user_id, data)
            return {
                **tools.title_brief(item.title, ctx),
                "priority": item.priority,
                "note": item.note,
            }

        return await run(work)

    # --- Prompts: ready-made requests the client can offer the user ------------------------

    @mcp.prompt(title="What should I watch or play next?")
    def recommend(mood: str = "anything", type: TitleType | None = None) -> str:
        """Three picks for tonight, based on the diary."""
        what = {"movie": "movies", "series": "series", "game": "games"}.get(type or "", "titles")
        return (
            f"Recommend three {what} for me. Mood: {mood}. Look at my diary and stats first, "
            "search the catalog, skip what I already logged or saved, and give one line on why "
            "each fits my taste."
        )

    @mcp.prompt(title="My year in review")
    def year_in_review() -> str:
        """A short, fun summary of what the user watched and played."""
        return (
            "Using my stats and diary, write a short year-in-review: what I watched and played, "
            "my favourites by rating, my top genres and one surprising pattern."
        )

    return mcp
