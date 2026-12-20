from pydantic import BaseModel, Field

from app.models.enums import TitleType


class TypeStats(BaseModel):
    type: TitleType
    completed: int
    in_progress: int
    dropped: int
    average_rating: float | None
    hours_played: float  # games only; 0 for movies and series


class GenreCount(BaseModel):
    genre: str
    count: int


class RatingCount(BaseModel):
    rating: int
    count: int


class MonthCount(BaseModel):
    """Titles completed in one month, by type."""

    month: str = Field(description="YYYY-MM")
    movie: int
    series: int
    game: int


class StatsRead(BaseModel):
    by_type: list[TypeStats]
    movie_minutes_watched: int
    top_genres: list[GenreCount]
    watchlist_size: int
    rating_distribution: list[RatingCount] = Field(
        description="How many entries got each rating, 1 to 10 (all ten, zeros included)"
    )
    completed_by_month: list[MonthCount] = Field(
        description="The last 12 months, oldest first, this month included (zeros included)"
    )
