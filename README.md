# EikoFilms

A diary for the **movies, series and video games** you watch and play: log them, rate them, and get
recommendations in natural language.

Native apps for Android (Kotlin + Jetpack Compose) and iOS (SwiftUI) on top of a Python backend with:

- **REST API** — FastAPI, PostgreSQL, SQLAlchemy 2, JWT auth
- **Semantic search (RAG)** — local embeddings + pgvector, hybrid with PostgreSQL full-text search
- **AI assistant** — Claude with tool calling and schema-validated JSON output
- **MCP server** — exposes your diary to Claude and other assistants

Catalog data comes from [TMDB](https://www.themoviedb.org/) (movies, series) and
[IGDB](https://www.igdb.com/) (video games). This product uses the TMDB API but is not
endorsed or certified by TMDB.

> 🚧 Work in progress — currently in **Phase 2** (Android app).

## Repository layout

```
EikoFilms/
├── backend/              FastAPI app
│   ├── app/api/          REST routes and dependencies
│   ├── app/catalog/      TMDB and IGDB clients behind one CatalogProvider interface
│   ├── app/services/     business logic shared by REST, the assistant and MCP
│   ├── app/models/       SQLAlchemy models
│   ├── app/schemas/      Pydantic request/response models
│   ├── migrations/       Alembic migrations
│   └── tests/
├── android/              Android app (Kotlin, Jetpack Compose, Hilt, Retrofit)
├── openapi/              API contract; the mobile clients are generated from it
├── docker/               local infrastructure (PostgreSQL init scripts)
├── docker-compose.yml    PostgreSQL 17 + pgvector
└── .github/workflows/    CI
```

Planned: `mcp-server/`, `ios/`, `evals/`, `docs/`.

## Running locally

Requirements: Docker (or OrbStack) and [uv](https://docs.astral.sh/uv/).

```bash
# 1. Start PostgreSQL with pgvector
docker compose up -d

# 2. Install dependencies and apply migrations
cd backend
cp .env.example .env    # then fill in the TMDB and IGDB keys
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

Tests run against a real PostgreSQL database (`eikofilms_test`, created by `docker compose`),
with an in-memory fake catalog so they never call TMDB or IGDB.

### End-to-end smoke test

With the API running, this checks the whole system as a client sees it, real TMDB and IGDB
included (auth, search ranking, details caching, diary, watchlist, privacy between users,
stats and concurrent searches). It creates throwaway `smoke+…@example.com` users.

```bash
cd backend
uv run python scripts/smoke_test.py                       # http://127.0.0.1:8000
uv run python scripts/smoke_test.py --base-url <url>
```

### Android app

Requirements: Android Studio (it bundles the JDK and the Android SDK). Minimum Android 10 (API 29).

```bash
# With the API running and an emulator (or a USB phone) connected:
adb reverse tcp:8000 tcp:8000   # the device's localhost:8000 → your Mac's API; repeat per boot
cd android
./gradlew installDebug          # or open android/ in Android Studio and press Run
./gradlew testDebugUnitTest     # unit tests + Compose UI tests (Robolectric, no emulator)
```

The app talks to `http://localhost:8000/` by default; build with `-PapiBaseUrl=<url>` to point it
elsewhere. The Retrofit client and models are **generated from `openapi/openapi.json`** at build
time, so the app can't drift from the API. After changing a route or schema, refresh the contract
(CI fails if you forget):

```bash
cd backend
PYTHONPATH=. uv run python scripts/export_openapi.py
```

Architecture: single activity, Compose UI with type-safe Navigation, MVVM (`ViewModel` +
`StateFlow`), Hilt for dependency injection, repositories over the generated API, and the JWT
stored in DataStore encrypted with Tink using a key kept in the Android Keystore.

## API

Interactive docs at `/docs` once the server is running. Everything except `/health` and
`/auth/*` needs a `Authorization: Bearer <token>` header.

| Method | Path                    | Description                                          |
| ------ | ----------------------- | ---------------------------------------------------- |
| GET    | `/health`               | API and database health                              |
| POST   | `/auth/register`        | Create an account, returns a JWT                     |
| POST   | `/auth/login`           | Log in, returns a JWT                                |
| GET    | `/users/me`             | Current user                                         |
| GET    | `/titles/search?q=`     | Search movies, series (TMDB) and games (IGDB)        |
| GET    | `/titles/{id}`          | Full details, fetched once and cached                |
| GET    | `/entries`              | Your diary, most recent first (filter, paginate)     |
| POST   | `/entries`              | Log a movie, series or game                          |
| GET    | `/entries/{id}`         | One entry                                            |
| PATCH  | `/entries/{id}`         | Update an entry                                      |
| DELETE | `/entries/{id}`         | Delete an entry                                      |
| GET    | `/watchlist`            | Your watchlist, by priority                          |
| POST   | `/watchlist`            | Add a title                                          |
| PATCH  | `/watchlist/{title_id}` | Change priority or note                              |
| DELETE | `/watchlist/{title_id}` | Remove a title                                       |
| GET    | `/stats/me`             | Totals, average ratings, hours played, top genres    |

## Roadmap

- [x] **Phase 0** — monorepo, Docker, FastAPI with JWT auth, CI
- [x] **Phase 1** — TMDB + IGDB catalog, diary, watchlist, stats
- [x] **Phase 2** — Android app (search, title details, diary, watchlist)
- [ ] **Phase 3** — embeddings, hybrid search, RAG evaluation set
- [ ] **Phase 4** — AI assistant with tool calling
- [ ] **Phase 5** — MCP server
- [ ] **Phase 6** — iOS app
- [ ] **Phase 7** — polish, metrics and demos
