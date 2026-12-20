import uuid
from datetime import date

from pydantic import BaseModel, ConfigDict, Field

from app.models.enums import CatalogSource, TitleType
from app.services.search import SearchMethod


class TitleDetails(BaseModel):
    """Type-specific extras. Every field is optional: each type only fills its own."""

    number_of_seasons: int | None = None  # series
    number_of_episodes: int | None = None  # series
    status: str | None = None  # series, e.g. "Ended", "Returning Series"
    game_modes: list[str] = []  # games, e.g. "Single player"


class TitleSummary(BaseModel):
    """Compact version, embedded in diary and watchlist items."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    type: TitleType
    title: str
    year: int | None
    poster_url: str | None


class TitleRead(TitleSummary):
    source: CatalogSource
    external_id: str
    original_title: str | None
    overview: str | None
    release_date: date | None
    genres: list[str]
    creators: list[str]
    platforms: list[str]
    runtime_minutes: int | None
    public_rating: float | None = Field(description="0-10, from TMDB or IGDB voters")
    rating_count: int | None = Field(description="Votes behind public_rating")
    details: TitleDetails


class DiscoverResult(BaseModel):
    title: TitleRead
    score: float = Field(description="Reciprocal Rank Fusion score: higher is more relevant")
    matched_by: list[SearchMethod] = Field(description="Which searches found this title")
