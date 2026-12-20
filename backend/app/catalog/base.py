"""Common contract for external catalogs (TMDB, IGDB...).

The rest of the app only sees CatalogItem and CatalogProvider, never TMDB or IGDB JSON.
"""

from datetime import date
from typing import Any, Protocol

from pydantic import BaseModel, Field

from app.models.enums import CatalogSource, TitleType


class CatalogItem(BaseModel):
    source: CatalogSource
    external_id: str
    type: TitleType
    title: str
    original_title: str | None = None
    overview: str | None = None
    release_date: date | None = None
    genres: list[str] = Field(default_factory=list)
    creators: list[str] = Field(default_factory=list)
    platforms: list[str] = Field(default_factory=list)
    runtime_minutes: int | None = None
    poster_url: str | None = None
    # Public rating on a 0-10 scale and how many votes it comes from (TMDB users, IGDB critics
    # and users); the vote count doubles as popularity.
    public_rating: float | None = None
    rating_count: int | None = None
    details: dict[str, Any] = Field(default_factory=dict)
    # True when this already has everything get_details() would return.
    complete: bool = False


class CatalogError(Exception):
    """The external catalog is misconfigured, unreachable or returned an error."""


class CatalogProvider(Protocol):
    source: CatalogSource
    types: frozenset[TitleType]

    async def search(self, query: str, type: TitleType, limit: int) -> list[CatalogItem]: ...

    async def get_details(self, external_id: str, type: TitleType) -> CatalogItem: ...

    async def popular(self, type: TitleType, page: int) -> list[CatalogItem]:
        """Well-known titles, most popular first; used to seed the local catalog."""
        ...


def parse_date(value: str | None) -> date | None:
    if not value:
        return None
    try:
        return date.fromisoformat(value)
    except ValueError:
        return None
