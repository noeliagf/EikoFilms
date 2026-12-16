import uuid
from datetime import date

from pydantic import BaseModel, ConfigDict

from app.models.enums import CatalogSource, TitleType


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
    details: TitleDetails
