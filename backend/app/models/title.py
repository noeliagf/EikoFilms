import uuid
from datetime import date, datetime
from typing import Any

from sqlalchemy import Date, DateTime, Integer, String, Text, UniqueConstraint
from sqlalchemy.dialects.postgresql import ARRAY, JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.models.enums import CatalogSource, TitleType
from app.models.mixins import TimestampMixin, str_enum


class Title(TimestampMixin, Base):
    """Local cache of a movie, series or game from TMDB or IGDB."""

    __tablename__ = "titles"
    __table_args__ = (UniqueConstraint("source", "external_id"),)

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    source: Mapped[CatalogSource] = mapped_column(str_enum(CatalogSource, "catalog_source"))
    external_id: Mapped[str] = mapped_column(String(32))
    type: Mapped[TitleType] = mapped_column(str_enum(TitleType, "title_type"), index=True)

    title: Mapped[str] = mapped_column(String(500))
    original_title: Mapped[str | None] = mapped_column(String(500))
    overview: Mapped[str | None] = mapped_column(Text)
    release_date: Mapped[date | None] = mapped_column(Date)
    genres: Mapped[list[str]] = mapped_column(ARRAY(String(100)), server_default="{}")
    # Directors (movies), creators (series) or developers (games).
    creators: Mapped[list[str]] = mapped_column(ARRAY(String(200)), server_default="{}")
    platforms: Mapped[list[str]] = mapped_column(ARRAY(String(100)), server_default="{}")
    runtime_minutes: Mapped[int | None] = mapped_column(Integer)
    poster_url: Mapped[str | None] = mapped_column(String(500))
    # Type-specific extras: seasons/episodes for series, game modes for games...
    details: Mapped[dict[str, Any]] = mapped_column(JSONB, server_default="{}")
    # Null until the full detail record has been fetched from the provider.
    details_synced_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    @property
    def year(self) -> int | None:
        return self.release_date.year if self.release_date else None
