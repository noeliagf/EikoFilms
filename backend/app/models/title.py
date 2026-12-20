import uuid
from datetime import date, datetime
from typing import Any

from pgvector.sqlalchemy import Vector
from sqlalchemy import (
    Computed,
    Date,
    DateTime,
    Float,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import ARRAY, JSONB, TSVECTOR
from sqlalchemy.orm import Mapped, deferred, mapped_column

from app.db.base import Base
from app.embeddings.base import EMBEDDING_DIM
from app.models.enums import CatalogSource, TitleType
from app.models.mixins import TimestampMixin, str_enum


class Title(TimestampMixin, Base):
    """Local cache of a movie, series or game from TMDB or IGDB."""

    __tablename__ = "titles"
    __table_args__ = (
        UniqueConstraint("source", "external_id"),
        # "Popular movies": the most voted titles of a type.
        Index("ix_titles_type_rating_count", "type", "rating_count"),
        # Keyword search: an inverted index over the words of each title.
        Index("ix_titles_search_vector", "search_vector", postgresql_using="gin"),
        # Semantic search: HNSW finds the nearest vectors without comparing against all.
        Index(
            "ix_titles_embedding",
            "embedding",
            postgresql_using="hnsw",
            postgresql_ops={"embedding": "vector_cosine_ops"},
        ),
    )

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
    # Public rating (0-10) and its number of votes, which also serves as popularity.
    public_rating: Mapped[float | None] = mapped_column(Float)
    rating_count: Mapped[int | None] = mapped_column(Integer)
    # Type-specific extras: seasons/episodes for series, game modes for games...
    details: Mapped[dict[str, Any]] = mapped_column(JSONB, server_default="{}")
    # Null until the full detail record has been fetched from the provider.
    details_synced_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    # --- Search (Phase 3). Deferred: only loaded when a query asks for them. ---
    # Words of the title (weight A) and overview (weight B), kept up to date by PostgreSQL.
    search_vector: Mapped[str] = deferred(
        mapped_column(
            TSVECTOR,
            Computed(
                "setweight(to_tsvector('english', coalesce(title, '')), 'A') || "
                "setweight(to_tsvector('english', coalesce(original_title, '')), 'A') || "
                "setweight(to_tsvector('english', coalesce(overview, '')), 'B')",
                persisted=True,
            ),
        )
    )
    # Meaning of the title's description, from the embedding model. Null until embedded.
    embedding: Mapped[list[float] | None] = deferred(mapped_column(Vector(EMBEDDING_DIM)))
    # Hash of (model + text) that produced the embedding: when either changes, re-embed.
    embedding_hash: Mapped[str | None] = mapped_column(String(64))

    @property
    def year(self) -> int | None:
        return self.release_date.year if self.release_date else None
