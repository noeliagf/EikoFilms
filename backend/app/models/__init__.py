# Import every model here so Alembic's autogenerate sees all tables.
from app.models.diary import DiaryEntry
from app.models.enums import CatalogSource, EntryStatus, TitleType
from app.models.title import Title
from app.models.user import User
from app.models.watchlist import WatchlistItem

__all__ = [
    "CatalogSource",
    "DiaryEntry",
    "EntryStatus",
    "Title",
    "TitleType",
    "User",
    "WatchlistItem",
]
