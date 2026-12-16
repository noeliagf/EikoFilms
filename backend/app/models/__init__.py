# Import every model here so Alembic's autogenerate sees all tables.
from app.models.user import User

__all__ = ["User"]
