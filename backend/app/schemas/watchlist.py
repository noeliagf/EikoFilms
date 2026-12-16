import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.title import TitleSummary

Priority = Field(default=0, ge=-100, le=100, description="Higher shows first")


class WatchlistAdd(BaseModel):
    title_id: uuid.UUID
    priority: int = Priority
    note: str | None = Field(default=None, max_length=2_000)


class WatchlistUpdate(BaseModel):
    priority: int | None = Field(default=None, ge=-100, le=100)
    note: str | None = Field(default=None, max_length=2_000)


class WatchlistItemRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    title: TitleSummary
    priority: int
    note: str | None
    added_at: datetime
