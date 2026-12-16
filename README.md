# EikoFilms

A diary for the **movies, series and video games** you watch and play: log them, rate them, and get
recommendations in natural language.

Native apps for Android (Kotlin + Jetpack Compose) and iOS (SwiftUI) on top of a Python backend with:

- **REST API** — FastAPI, PostgreSQL, SQLAlchemy 2, JWT auth
- **Semantic search (RAG)** — local embeddings + pgvector, hybrid with PostgreSQL full-text search
- **AI assistant** — Claude with tool calling and schema-validated JSON output
- **MCP server** — exposes your diary to Claude and other assistants

Catalog data comes from [TMDB](https://www.themoviedb.org/) (movies, series) and
[IGDB](https://www.igdb.com/) (video games).

> 🚧 Work in progress — currently in **Phase 0** (foundation).

## Repository layout

```
EikoFilms/
├── backend/              FastAPI app
│   ├── app/api/          REST routes and dependencies
│   ├── app/services/     business logic shared by REST, the assistant and MCP
│   ├── app/models/       SQLAlchemy models
│   ├── app/schemas/      Pydantic request/response models
│   ├── migrations/       Alembic migrations
│   └── tests/
├── docker/               local infrastructure (PostgreSQL init scripts)
├── docker-compose.yml    PostgreSQL 17 + pgvector
└── .github/workflows/    CI
```

Planned: `mcp-server/`, `android/`, `ios/`, `evals/`, `docs/`.

## Running locally

Requirements: Docker (or OrbStack) and [uv](https://docs.astral.sh/uv/).

```bash
# 1. Start PostgreSQL with pgvector
docker compose up -d

# 2. Install dependencies and apply migrations
cd backend
cp .env.example .env
uv sync
uv run alembic upgrade head

# 3. Start the API (auto-reload) — docs at http://localhost:8000/docs
uv run fastapi dev app/main.py
```

### Tests and lint

```bash
cd backend
uv run pytest
uv run ruff check . && uv run ruff format --check .
```

Tests run against a real PostgreSQL database (`eikofilms_test`, created by `docker compose`).

## API (so far)

| Method | Path             | Description                          |
| ------ | ---------------- | ------------------------------------ |
| GET    | `/health`        | API and database health              |
| POST   | `/auth/register` | Create an account, returns a JWT     |
| POST   | `/auth/login`    | Log in, returns a JWT                |
| GET    | `/users/me`      | Current user (requires Bearer token) |

## Roadmap

- [x] **Phase 0** — monorepo, Docker, FastAPI with JWT auth, CI
- [ ] **Phase 1** — TMDB + IGDB catalog, diary, watchlist
- [ ] **Phase 2** — Android app
- [ ] **Phase 3** — embeddings, hybrid search, RAG evaluation set
- [ ] **Phase 4** — AI assistant with tool calling
- [ ] **Phase 5** — MCP server
- [ ] **Phase 6** — iOS app
- [ ] **Phase 7** — polish, metrics and demos
