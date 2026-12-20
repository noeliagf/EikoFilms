import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

import anthropic
import httpx
from anthropic import AsyncAnthropic
from fastapi import FastAPI, Request, status
from fastapi.responses import JSONResponse
from fastapi.routing import APIRoute

from app.api.routes import assistant, auth, entries, health, home, stats, titles, users, watchlist
from app.assistant.service import AssistantUnavailableError
from app.catalog.base import CatalogError
from app.catalog.registry import build_catalog
from app.core.config import get_settings
from app.embeddings import FastEmbedEmbedder
from app.services.errors import ConflictError, InvalidInputError, NotFoundError

logger = logging.getLogger(__name__)


def build_claude(settings) -> AsyncAnthropic | None:
    """No key in .env: the SDK uses ANTHROPIC_API_KEY or an `ant auth login` profile.

    A broken profile must not take the whole API down: the assistant answers 503 instead.
    """
    try:
        return AsyncAnthropic(api_key=settings.anthropic_api_key or None)
    except anthropic.CredentialsError as exc:
        logger.warning("Assistant disabled: %s", exc)
        return None


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    # One shared HTTP client (connection pooling) for every call to TMDB and IGDB.
    async with httpx.AsyncClient(timeout=httpx.Timeout(10.0)) as http:
        settings = get_settings()
        app.state.catalog = build_catalog(http, settings)
        app.state.embedder = FastEmbedEmbedder(
            settings.embedding_model, cache_dir=settings.embedding_cache_dir
        )
        app.state.claude = build_claude(settings)
        yield


def _operation_id(route: APIRoute) -> str:
    # Clean OpenAPI operation ids -> clean method names in the generated Kotlin/Swift clients.
    return route.name


app = FastAPI(
    title="EikoFilms API",
    version="0.2.0",
    description=(
        "Diary of movies, series and video games, with semantic search and an AI assistant."
    ),
    lifespan=lifespan,
    generate_unique_id_function=_operation_id,
)

for router in (health, auth, users, home, titles, entries, watchlist, stats, assistant):
    app.include_router(router.router)


# Domain errors -> HTTP. Services stay free of HTTP concerns.
_STATUS_BY_ERROR = {
    NotFoundError: status.HTTP_404_NOT_FOUND,
    ConflictError: status.HTTP_409_CONFLICT,
    InvalidInputError: status.HTTP_422_UNPROCESSABLE_CONTENT,
    AssistantUnavailableError: status.HTTP_503_SERVICE_UNAVAILABLE,
}


def _domain_error_handler(code: int):
    async def handler(_: Request, exc: Exception) -> JSONResponse:
        return JSONResponse(status_code=code, content={"detail": str(exc)})

    return handler


for error_cls, code in _STATUS_BY_ERROR.items():
    app.add_exception_handler(error_cls, _domain_error_handler(code))


@app.exception_handler(CatalogError)
async def catalog_error_handler(_: Request, exc: CatalogError) -> JSONResponse:
    logger.error("Catalog error: %s", exc)
    return JSONResponse(
        status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        content={"detail": "The movie/game catalog is temporarily unavailable"},
    )
