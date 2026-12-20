"""Test setup: a real PostgreSQL database (eikofilms_test), emptied before each test."""

import os
from collections.abc import AsyncIterator

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import text
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.pool import NullPool

import app.models  # noqa: F401  (registers all tables)
from app.api.deps import get_catalog, get_claude, get_embedder, get_session_factory
from app.catalog.registry import Catalog
from app.db.base import Base
from app.db.session import get_session
from app.main import app
from app.services.catalog import upsert_titles
from app.services.embeddings import embed_all
from tests.fakes import CATALOG, FakeClaude, FakeEmbedder, FakeProvider, build_fake_catalog

TEST_DATABASE_URL = os.getenv(
    "TEST_DATABASE_URL", "postgresql+asyncpg://eiko:eiko@localhost:5432/eikofilms_test"
)


@pytest.fixture(scope="session")
async def engine() -> AsyncIterator[AsyncEngine]:
    engine = create_async_engine(TEST_DATABASE_URL, poolclass=NullPool)
    async with engine.begin() as conn:
        await conn.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))
        await conn.run_sync(Base.metadata.drop_all)
        await conn.run_sync(Base.metadata.create_all)
    yield engine
    await engine.dispose()


@pytest.fixture
async def session_factory(engine: AsyncEngine) -> async_sessionmaker[AsyncSession]:
    async with engine.begin() as conn:
        for table in reversed(Base.metadata.sorted_tables):
            await conn.execute(table.delete())
    return async_sessionmaker(engine, expire_on_commit=False)


@pytest.fixture
def fake_catalog() -> tuple[Catalog, FakeProvider, FakeProvider]:
    return build_fake_catalog()


@pytest.fixture
def tmdb(fake_catalog) -> FakeProvider:
    return fake_catalog[1]


@pytest.fixture
def igdb(fake_catalog) -> FakeProvider:
    return fake_catalog[2]


@pytest.fixture
def embedder() -> FakeEmbedder:
    return FakeEmbedder()


@pytest.fixture
def claude() -> FakeClaude:
    """Empty script: each test sets claude.script to the responses it needs."""
    return FakeClaude()


@pytest.fixture
async def client(
    session_factory: async_sessionmaker[AsyncSession],
    fake_catalog,
    embedder: FakeEmbedder,
    claude: FakeClaude,
) -> AsyncIterator[AsyncClient]:
    async def override_get_session() -> AsyncIterator[AsyncSession]:
        async with session_factory() as session:
            yield session

    app.dependency_overrides[get_session] = override_get_session
    app.dependency_overrides[get_catalog] = lambda: fake_catalog[0]
    app.dependency_overrides[get_embedder] = lambda: embedder
    app.dependency_overrides[get_session_factory] = lambda: session_factory
    app.dependency_overrides[get_claude] = lambda: claude
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        yield client
    app.dependency_overrides.clear()


async def _auth_headers(client: AsyncClient, email: str) -> dict[str, str]:
    response = await client.post(
        "/auth/register", json={"email": email, "password": "correct-horse-battery"}
    )
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


@pytest.fixture
async def auth(client: AsyncClient) -> dict[str, str]:
    """Headers for a freshly registered user."""
    return await _auth_headers(client, "ada@example.com")


@pytest.fixture
async def other_auth(client: AsyncClient) -> dict[str, str]:
    """Headers for a second user, to test that data is private."""
    return await _auth_headers(client, "grace@example.com")


async def find_title(client: AsyncClient, auth: dict[str, str], q: str, type: str) -> dict:
    """Search through the API and return the first result (its id is our internal UUID)."""
    response = await client.get("/titles/search", params={"q": q, "type": type}, headers=auth)
    assert response.status_code == 200, response.text
    return response.json()[0]


@pytest.fixture
async def titles(session_factory, embedder) -> dict[str, str]:
    """The test catalog, embedded: {name: id}."""
    async with session_factory() as session:
        saved = await upsert_titles(session, CATALOG)
        await embed_all(session, embedder)
        return {t.title: str(t.id) for t in saved}


@pytest.fixture
async def diary(client, auth, titles) -> None:
    """Ada loved The Martian and Arrival, disliked The Bear, saved Stardew Valley for later."""
    for name, rating, review in [
        ("The Martian", 9, "Science that saves the day."),
        ("Arrival", 10, "Thoughtful first contact."),
        ("The Bear", 3, None),
    ]:
        response = await client.post(
            "/entries",
            json={"title_id": titles[name], "rating": rating, "review": review},
            headers=auth,
        )
        assert response.status_code == 201, response.text
    response = await client.post(
        "/watchlist", json={"title_id": titles["Stardew Valley"], "priority": 2}, headers=auth
    )
    assert response.status_code == 201, response.text
