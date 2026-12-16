import uuid
from datetime import date
from typing import Any

from pydantic import BaseModel, ConfigDict

from app.models.enums import CatalogSource, TitleType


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
    details: dict[str, Any]
