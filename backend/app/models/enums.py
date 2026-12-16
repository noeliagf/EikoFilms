from enum import StrEnum


class TitleType(StrEnum):
    MOVIE = "movie"
    SERIES = "series"
    GAME = "game"


class CatalogSource(StrEnum):
    TMDB = "tmdb"
    IGDB = "igdb"


class EntryStatus(StrEnum):
    IN_PROGRESS = "in_progress"  # watching / playing
    COMPLETED = "completed"
    DROPPED = "dropped"
