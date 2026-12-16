import uuid
from datetime import date
from decimal import Decimal

from sqlalchemy import CheckConstraint, Date, ForeignKey, Index, Numeric, SmallInteger, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.models.enums import EntryStatus
from app.models.mixins import TimestampMixin, str_enum
from app.models.title import Title


class DiaryEntry(TimestampMixin, Base):
    """One viewing or playthrough. Rewatches and replays are separate entries."""

    __tablename__ = "diary_entries"
    __table_args__ = (
        CheckConstraint("rating BETWEEN 1 AND 10", name="rating_range"),
        CheckConstraint("hours_played >= 0", name="hours_played_positive"),
        CheckConstraint(
            "started_on IS NULL OR finished_on IS NULL OR finished_on >= started_on",
            name="dates_in_order",
        ),
        Index("ix_diary_entries_user_finished", "user_id", "finished_on"),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    title_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("titles.id", ondelete="RESTRICT"))
    status: Mapped[EntryStatus] = mapped_column(str_enum(EntryStatus, "entry_status"))
    started_on: Mapped[date | None] = mapped_column(Date)
    finished_on: Mapped[date | None] = mapped_column(Date)
    rating: Mapped[int | None] = mapped_column(SmallInteger)
    review: Mapped[str | None] = mapped_column(Text)
    # Games only.
    platform: Mapped[str | None] = mapped_column(String(100))
    hours_played: Mapped[Decimal | None] = mapped_column(Numeric(6, 1))

    # lazy="raise": forces explicit eager loading, so async code never does hidden queries.
    title: Mapped[Title] = relationship(lazy="raise")
