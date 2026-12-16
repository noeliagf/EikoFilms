from pydantic import BaseModel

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


class StatsRead(BaseModel):
    by_type: list[TypeStats]
    movie_minutes_watched: int
    top_genres: list[GenreCount]
    watchlist_size: int
