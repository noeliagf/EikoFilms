from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """App configuration, read from environment variables or backend/.env."""

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str = "postgresql+asyncpg://eiko:eiko@localhost:5432/eikofilms"
    jwt_secret: str = "dev-only-insecure-secret-change-me-0123456789"
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 60 * 24 * 7  # one week

    # External catalogs. Empty means "not configured": those searches return 503.
    tmdb_read_token: str = ""
    igdb_client_id: str = ""
    igdb_client_secret: str = ""


@lru_cache
def get_settings() -> Settings:
    return Settings()
