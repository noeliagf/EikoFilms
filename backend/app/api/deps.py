import uuid
from typing import Annotated

import jwt
from anthropic import AsyncAnthropic
from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.assistant.service import AssistantUnavailableError
from app.catalog.registry import Catalog
from app.core.security import decode_access_token
from app.db.session import SessionLocal, get_session
from app.embeddings import Embedder
from app.models import User
from app.services import auth as auth_service

SessionDep = Annotated[AsyncSession, Depends(get_session)]

_bearer = HTTPBearer(auto_error=False)


async def get_current_user(
    session: SessionDep,
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer)],
) -> User:
    unauthorized = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )
    if credentials is None:
        raise unauthorized
    try:
        user_id = uuid.UUID(decode_access_token(credentials.credentials))
    except (jwt.InvalidTokenError, ValueError):
        raise unauthorized from None
    user = await auth_service.get_user(session, user_id)
    if user is None:
        raise unauthorized
    return user


CurrentUser = Annotated[User, Depends(get_current_user)]


def get_catalog(request: Request) -> Catalog:
    """The Catalog is built once at startup (see lifespan in app/main.py)."""
    return request.app.state.catalog


CatalogDep = Annotated[Catalog, Depends(get_catalog)]


def get_embedder(request: Request) -> Embedder:
    """The embedding model, created once at startup and loaded on first use."""
    return request.app.state.embedder


EmbedderDep = Annotated[Embedder, Depends(get_embedder)]


def get_session_factory() -> async_sessionmaker[AsyncSession]:
    """For work that outlives the request (background tasks open their own session)."""
    return SessionLocal


SessionFactoryDep = Annotated[async_sessionmaker[AsyncSession], Depends(get_session_factory)]


def get_claude(request: Request) -> AsyncAnthropic | None:
    """The Claude client, created once at startup (it only connects when used), or None when
    there are no credentials: an unconfigured client fails with a bare TypeError (a 500).

    Returning None instead of raising here lets the route check the login and the body first:
    a dependency that raises would answer 503 even to anonymous or malformed requests.
    """
    claude: AsyncAnthropic | None = request.app.state.claude
    if claude is None or (
        claude.api_key is None and claude.auth_token is None and claude.credentials is None
    ):
        return None
    return claude


def require_claude(claude: AsyncAnthropic | None) -> AsyncAnthropic:
    if claude is None:
        raise AssistantUnavailableError(
            "The assistant is not configured: set ANTHROPIC_API_KEY or run `ant auth login`"
        )
    return claude


ClaudeDep = Annotated[AsyncAnthropic | None, Depends(get_claude)]
