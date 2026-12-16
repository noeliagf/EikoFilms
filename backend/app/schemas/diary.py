import uuid
from datetime import date, datetime
from typing import Self

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.models.enums import EntryStatus
from app.schemas.common import Page
from app.schemas.title import TitleSummary

Rating = Field(default=None, ge=1, le=10, description="1 to 10")
Hours = Field(default=None, ge=0, le=99999, description="Games only; stored with one decimal")


class EntryCreate(BaseModel):
    title_id: uuid.UUID
    status: EntryStatus = EntryStatus.COMPLETED
    started_on: date | None = None
    finished_on: date | None = None
    rating: int | None = Rating
    review: str | None = Field(default=None, max_length=10_000)
    platform: str | None = Field(default=None, max_length=100)
    hours_played: float | None = Hours

    @model_validator(mode="after")
    def check_dates(self) -> Self:
        if self.started_on and self.finished_on and self.finished_on < self.started_on:
            raise ValueError("finished_on cannot be before started_on")
        return self


class EntryUpdate(BaseModel):
    """PATCH body: only the fields sent are changed; send null to clear one."""

    status: EntryStatus | None = None
    started_on: date | None = None
    finished_on: date | None = None
    rating: int | None = Rating
    review: str | None = Field(default=None, max_length=10_000)
    platform: str | None = Field(default=None, max_length=100)
    hours_played: float | None = Hours


class EntryRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    title: TitleSummary
    status: EntryStatus
    started_on: date | None
    finished_on: date | None
    rating: int | None
    review: str | None
    platform: str | None
    hours_played: float | None
    created_at: datetime
    updated_at: datetime


class EntryPage(Page[EntryRead]):
    """A named subclass gives the OpenAPI schema (and generated clients) a clean name."""
