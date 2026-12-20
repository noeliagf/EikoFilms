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

> 🚧 Work in progress — currently in **Phase 5** (MCP server).

## Repository layout

```
EikoFilms/
├── backend/              FastAPI app
│   ├── app/api/          REST routes and dependencies
│   ├── app/catalog/      TMDB and IGDB clients behind one CatalogProvider interface
│   ├── app/services/     business logic shared by REST, the assistant and MCP
│   ├── app/assistant/    Claude tool-calling loop and its tools
│   ├── app/mcp_server/   MCP server (stdio) reusing the assistant's tools
│   ├── app/models/       SQLAlchemy models
│   ├── app/schemas/      Pydantic request/response models
│   ├── migrations/       Alembic migrations
│   └── tests/
├── android/              Android app (Kotlin, Jetpack Compose, Hilt, Retrofit)
├── ios/                  iOS app (SwiftUI, Swift Charts; no third-party dependencies)
├── openapi/              API contract; Android generates its client from it, iOS tests against it
├── docker/               local infrastructure (PostgreSQL init scripts)
├── docker-compose.yml    PostgreSQL 17 + pgvector
└── .github/workflows/    CI
```

Planned: `docs/`.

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

Five tabs: **Home** (rows of posters: what you're in the middle of, your watchlist, "because you
loved X" and what's popular), **Search** (by name against TMDB and IGDB, or by description against
the local catalog, with suggestions before you type), **Assistant** (chat with the AI assistant; its
recommendations open the title page; needs Claude credentials on the API, otherwise it explains
why it can't answer), **Diary** (with a stats screen: finished per month, your ratings, by type,
top genres, drawn with Compose `Canvas`) and **Watchlist**. Title pages show
the public rating and a "More like this" row.

For screenshots, create a demo account with a filled-in diary (needs a seeded catalog):

```bash
cd backend
PYTHONPATH=. uv run python scripts/seed_demo_user.py   # screens@eikofilms.dev / eikofilms-demo
```

Architecture: single activity, Compose UI with type-safe Navigation, MVVM (`ViewModel` +
`StateFlow`), Hilt for dependency injection, repositories over the generated API, and the JWT
stored in DataStore encrypted with Tink using a key kept in the Android Keystore.

### iOS app

Requirements: Xcode 16 or later. Minimum iOS 18.

```bash
open ios/EikoFilms.xcodeproj     # pick an iPhone simulator and press Run (⌘R), API running
```

The simulator shares your Mac's network, so the app reaches the API at `http://localhost:8000`
with no extra step (change `API_BASE_URL` in the build settings to point it elsewhere). The same
five tabs and screens as on Android, in SwiftUI: stats are drawn with Swift Charts (tap a month to
see its breakdown), and the JWT is kept in the Keychain.

Tests (⌘U in Xcode, or from a terminal):

```bash
cd ios
xcodebuild test -project EikoFilms.xcodeproj -scheme EikoFilms \
  -destination 'platform=iOS Simulator,name=iPhone 17'
```

- **Unit tests** (Swift Testing): every view model against an in-memory fake backend (debounced
  search where a newer query wins over a slower older one, optimistic deletes that undo on
  failure, the chat history kept within the API's limits…), and the HTTP client against a stubbed
  `URLProtocol` (auth header, a 401 logs you out, FastAPI error messages, dates).
- **Contract tests**: instead of generating code, the tests read `openapi/openapi.json`, build
  example responses from its schemas (with every field, and with only the required ones) and
  decode them into the Swift models; requests may only send fields the API knows. A backend
  change that breaks the app fails here, not on a phone.
- **UI tests** (XCUITest): log in, open a title from Home, log it, find it in the diary; a wrong
  password; ask the assistant. The app is launched with `-ui-testing`, which swaps the network for
  a small in-memory demo backend, so they need no server.

The Xcode project is generated (`ios/scripts/generate_project.py`) and uses folder-synchronized
groups: new Swift files under `EikoFilms/`, `EikoFilmsTests/` or `EikoFilmsUITests/` are picked
up without touching the project. Architecture: MVVM with `@Observable` view models on the main
actor, `async`/`await` services behind protocols (the real `APIClient`, the demo backend and the
test fakes all implement them), and a `NavigationStack` per tab.

### Semantic search and its evaluation

`/titles/discover` searches the titles already in the local catalog, by name or by description
("astronaut stranded on Mars", or in Spanish: "juego relajante de cultivar una granja"):

- **Keyword**: PostgreSQL full-text search (`tsvector` + GIN index, English stemming).
- **Semantic**: each title is embedded locally with
  [fastembed](https://github.com/qdrant/fastembed) (ONNX, no GPU, no API key) using the
  multilingual `paraphrase-multilingual-MiniLM-L12-v2`; pgvector finds the nearest ones with an
  HNSW index (cosine distance).
- **Hybrid** (default): both rankings merged with Reciprocal Rank Fusion.

New titles are embedded in the background after `/titles/search` caches them. To fill the
catalog with ~1,200 well-known titles and measure search quality:

```bash
cd backend
PYTHONPATH=. uv run python scripts/seed_catalog.py   # downloads the model (~220 MB) once
PYTHONPATH=. uv run python scripts/eval_search.py    # writes evals/search/results/<model>.md
PYTHONPATH=. uv run python scripts/embed_titles.py   # re-embed after changing EMBEDDING_MODEL
```

The evaluation set (`evals/search/queries.jsonl`) has 42 queries: by name, by description, and
in Spanish. Current results (top 10, 1,319 titles):

| Mode     | Hit@1 | Recall@5 | Recall@10 | MRR  |
| -------- | ----- | -------- | --------- | ---- |
| hybrid   | 0.48  | 0.80     | 0.92      | 0.61 |
| semantic | 0.48  | 0.77     | 0.92      | 0.61 |
| keyword  | 0.14  | 0.24     | 0.24      | 0.18 |

### AI assistant

`POST /assistant/chat` takes the conversation so far and answers with a reply, up to five
recommended titles (each with a reason) and the list of lookups it made. Claude
(`claude-opus-5-5`) runs a tool-calling loop over five read-only tools scoped to the logged-in
user: `get_my_diary`, `get_my_stats`, `get_my_watchlist`, `search_catalog` (the hybrid search
above) and `get_title`. The final answer is JSON constrained by a schema (structured outputs),
and every recommended id is checked against what the tools returned, so an invented title never
reaches the user.

Credentials: run `ant auth login` once, or set `ANTHROPIC_API_KEY` in `backend/.env`. Without
either, the endpoint answers 503 and the rest of the API works as usual. Tests use a scripted
fake Claude and never call the API.

### MCP server

The diary is also an [MCP](https://modelcontextprotocol.io) server, so Claude Code, Claude Desktop
or any other MCP client can read it and add to it. It reuses the assistant's five read tools and
adds two write tools:

| Tool               | Does                                                    | Hint      |
|--------------------|---------------------------------------------------------|-----------|
| `get_my_diary`     | Diary entries, filtered by type, status or min rating   | read-only |
| `get_my_stats`     | Totals, average ratings, hours, top genres              | read-only |
| `get_my_watchlist` | Saved titles, highest priority first                    | read-only |
| `search_catalog`   | Hybrid semantic + keyword search, in any language       | read-only |
| `get_title`        | Full details of one title                               | read-only |
| `log_entry`        | Add a title to the diary (takes it off the watchlist)   | write     |
| `add_to_watchlist` | Save a title for later                                  | write     |

It also offers two prompts, `recommend` (mood, type) and `year_in_review`. Clients ask before
running a tool not marked read-only.

It runs locally over stdio and acts as one account, set with `MCP_USER_EMAIL`:

```bash
cd backend && MCP_USER_EMAIL=you@example.com uv run python -m app.mcp_server
```

- **Claude Code**: the repo's [`.mcp.json`](.mcp.json) registers it (defaulting to
  `demo@eikofilms.dev`); approve it when a new session in this folder asks.
- **Claude Desktop**: add to `claude_desktop_config.json`, with absolute paths:

  ```json
  {
    "mcpServers": {
      "eikofilms": {
        "command": "/opt/homebrew/bin/uv",
        "args": ["run", "--directory", "/path/to/EikoFilms/backend", "python", "-m", "app.mcp_server"],
        "env": { "MCP_USER_EMAIL": "you@example.com" }
      }
    }
  }
  ```

The database (`docker compose up -d`) must be running. The server trusts whoever starts it, as
it uses the backend's own database credentials.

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
| GET    | `/titles/discover?q=`   | Hybrid search of the local catalog, by meaning       |
| POST   | `/assistant/chat`       | Ask the AI assistant about your diary or what's next |
| GET    | `/titles/{id}`          | Full details, fetched once and cached                |
| GET    | `/titles/{id}/similar`  | Titles like this one, by meaning (well-known only)  |
| GET    | `/home`                 | Home screen rows: continue, up next, picks, popular  |
| GET    | `/entries`              | Your diary, most recent first (filter, paginate)     |
| POST   | `/entries`              | Log a movie, series or game                          |
| GET    | `/entries/{id}`         | One entry                                            |
| PATCH  | `/entries/{id}`         | Update an entry                                      |
| DELETE | `/entries/{id}`         | Delete an entry                                      |
| GET    | `/watchlist`            | Your watchlist, by priority                          |
| POST   | `/watchlist`            | Add a title                                          |
| PATCH  | `/watchlist/{title_id}` | Change priority or note                              |
| DELETE | `/watchlist/{title_id}` | Remove a title                                       |
| GET    | `/stats/me`             | Totals, ratings, hours, genres, finished per month   |

## Roadmap

- [x] **Phase 0** — monorepo, Docker, FastAPI with JWT auth, CI
- [x] **Phase 1** — TMDB + IGDB catalog, diary, watchlist, stats
- [x] **Phase 2** — Android app (search, title details, diary, watchlist)
- [x] **Phase 3** — embeddings, hybrid search, RAG evaluation set
- [x] **Phase 4** — AI assistant with tool calling
- [x] **Phase 5** — MCP server
- [x] **Phase 6** — iOS app
- [ ] **Phase 7** — polish, metrics and demos
