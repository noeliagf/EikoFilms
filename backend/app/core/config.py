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

    # Local embeddings (fastembed / ONNX). Multilingual, so Spanish queries match English
    # overviews. Changing the model re-embeds every title (scripts/embed_titles.py).
    embedding_model: str = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"
    # Where the model is downloaded (~220 MB) the first time it's used. Gitignored.
    embedding_cache_dir: str = ".cache/fastembed"

    # AI assistant (Claude). Empty key: the SDK falls back to ANTHROPIC_API_KEY or an
    # `ant auth login` profile; with neither, /assistant/chat answers 503.
    anthropic_api_key: str = ""
    assistant_model: str = "claude-opus-5-5"
    assistant_effort: str = "medium"  # low | medium | high | xhigh | max

    # MCP server (stdio): it acts as this user. Run it with `python -m app.mcp_server`.
    mcp_user_email: str = ""


@lru_cache
def get_settings() -> Settings:
    return Settings()
