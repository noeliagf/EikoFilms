"""End-to-end smoke test against a running API, with the real TMDB and IGDB behind it.

Unlike tests/ (fast, isolated, fake catalog), this checks the whole system as a client sees it.

    uv run python scripts/smoke_test.py                # http://127.0.0.1:8000
    uv run python scripts/smoke_test.py --base-url URL

Creates a throwaway user (smoke+<timestamp>@example.com) and its data. Exit code 1 on failure.
"""

import argparse
import asyncio
import sys
import time
from collections.abc import Callable
from typing import Any

import httpx

PASSWORD = "smoke-test-password"
results: list[tuple[str, str, bool, str]] = []
section = ""


def check(name: str, ok: bool, detail: Any = "") -> bool:
    results.append((section, name, bool(ok), "" if ok else str(detail)[:200]))
    print(f"  {'✓' if ok else '✗'} {name}" + ("" if ok else f"  →  {str(detail)[:200]}"))
    return bool(ok)


def expect(name: str, response: httpx.Response, status: int, extra: Callable | None = None):
    ok = response.status_code == status
    detail = f"HTTP {response.status_code}: {response.text[:150]}"
    if ok and extra is not None:
        try:
            ok = bool(extra(response.json() if response.content else None))
            detail = f"unexpected body: {response.text[:150]}"
        except Exception as exc:  # noqa: BLE001
            ok, detail = False, f"{type(exc).__name__}: {exc}"
    check(name, ok, detail)
    return response


def start(name: str) -> None:
    global section
    section = name
    print(f"\n{name}")


async def main(base_url: str) -> int:
    async with httpx.AsyncClient(base_url=base_url, timeout=30) as api:
        email = f"smoke+{int(time.time())}@example.com"

        # ------------------------------------------------------------------ health
        start("Health")
        expect("GET /health", await api.get("/health"), 200, lambda b: b["status"] == "ok")

        # -------------------------------------------------------------------- auth
        start("Auth")
        creds = {"email": email, "password": PASSWORD}
        r = expect(
            "register",
            await api.post("/auth/register", json=creds),
            201,
            lambda b: b["access_token"],
        )
        if r.status_code != 201:
            print("\nCannot continue without a user.")
            return 1
        expect("register duplicate → 409", await api.post("/auth/register", json=creds), 409)
        expect(
            "register same email, other case → 409",
            await api.post("/auth/register", json={**creds, "email": email.upper()}),
            409,
        )
        expect(
            "short password → 422",
            await api.post("/auth/register", json={"email": "x" + email, "password": "short"}),
            422,
        )
        expect(
            "invalid email → 422",
            await api.post("/auth/register", json={"email": "nope", "password": PASSWORD}),
            422,
        )
        expect("missing body → 422", await api.post("/auth/register"), 422)
        r = expect("login", await api.post("/auth/login", json=creds), 200)
        token = r.json()["access_token"]
        auth = {"Authorization": f"Bearer {token}"}
        expect(
            "login wrong password → 401",
            await api.post("/auth/login", json={**creds, "password": "wrong-password"}),
            401,
        )
        expect(
            "login unknown email → 401",
            await api.post("/auth/login", json={**creds, "email": "ghost" + email}),
            401,
        )
        expect(
            "GET /users/me",
            await api.get("/users/me", headers=auth),
            200,
            lambda b: b["email"] == email and "password_hash" not in b,
        )
        expect("/users/me without token → 401", await api.get("/users/me"), 401)
        expect(
            "/users/me garbage token → 401",
            await api.get("/users/me", headers={"Authorization": "Bearer abc.def.ghi"}),
            401,
        )
        expect(
            "/users/me wrong scheme → 401",
            await api.get("/users/me", headers={"Authorization": f"Basic {token}"}),
            401,
        )

        other = {"email": "other-" + email, "password": PASSWORD}
        other_token = (await api.post("/auth/register", json=other)).json()["access_token"]
        other_auth = {"Authorization": f"Bearer {other_token}"}

        # ------------------------------------------------------------------ search
        start("Search (real TMDB + IGDB)")

        async def search(q: str, type: str | None = None, **params) -> httpx.Response:
            p = {"q": q, **params}
            if type:
                p["type"] = type
            return await api.get("/titles/search", params=p, headers=auth)

        def top_is(expected: str):
            return lambda b: b and b[0]["title"] == expected

        def top_is_t(expected: str):  # for /titles/discover, where results wrap the title
            return lambda b: b and b[0]["title"]["title"] == expected

        queries_for_discover = [
            "time travel",
            "zombies",
            "space marines",
            "pirates",
            "detective in london",
            "farm",
            "boxing",
            "vampires",
            "robots",
            "ocean",
        ]

        expect("no token → 401", await api.get("/titles/search", params={"q": "dune"}), 401)
        expect("empty q → 422", await search(""), 422)
        expect("missing q → 422", await api.get("/titles/search", headers=auth), 422)
        expect("limit 21 → 422", await search("dune", limit=21), 422)
        expect("limit 0 → 422", await search("dune", limit=0), 422)
        expect("unknown type → 422", await search("dune", "book"), 422)
        expect("q longer than 200 → 422", await search("a" * 201), 422)

        t0 = time.perf_counter()
        r = expect(
            "'dune' all types mixes movie, series, game",
            await search("dune"),
            200,
            lambda b: {"movie", "series", "game"} <= {t["type"] for t in b},
        )
        search_ms = (time.perf_counter() - t0) * 1000
        expect("'dune' limit respected", await search("dune", limit=4), 200, lambda b: len(b) == 4)
        expect(
            "movie 'the godfather' → The Godfather",
            await search("the godfather", "movie"),
            200,
            top_is("The Godfather"),
        )
        expect(
            "series 'breaking bad' → Breaking Bad",
            await search("breaking bad", "series"),
            200,
            top_is("Breaking Bad"),
        )
        expect(
            "game 'hollow knight' → Hollow Knight",
            await search("hollow knight", "game"),
            200,
            top_is("Hollow Knight"),
        )
        expect(
            "game 'elden ring' → Elden Ring",
            await search("elden ring", "game"),
            200,
            top_is("Elden Ring"),
        )
        expect(
            "game 'zelda breath of the wild' → main game first",
            await search("zelda breath of the wild", "game"),
            200,
            top_is("The Legend of Zelda: Breath of the Wild"),
        )
        expect(
            "game 'the last of us' has no DLC/bundles",
            await search("the last of us", "game"),
            200,
            lambda b: b and all("Bundle" not in t["title"] for t in b),
        )
        expect(
            "accents: 'amélie' finds the movie",
            await search("amélie", "movie"),
            200,
            lambda b: any("Amélie" in t["title"] or "Amelie" in t["title"] for t in b),
        )
        expect(
            "series in Spanish: 'la casa de papel'",
            await search("la casa de papel", "series"),
            200,
            lambda b: len(b) > 0,
        )
        expect(
            "quotes and backslash in query don't break IGDB",
            await search('zelda "botw" \\ ; fields *', "game"),
            200,
        )
        expect("SQL-looking query is harmless", await search("'; DROP TABLE titles; --"), 200)
        expect(
            "nonsense query → 200 and empty list", await search("xqzjvwkpl"), 200, lambda b: b == []
        )
        expect(
            "results carry posters",
            await search("interstellar", "movie"),
            200,
            lambda b: b[0]["poster_url"].startswith("https://image.tmdb.org/"),
        )
        first = (await search("interstellar", "movie")).json()[0]["id"]
        again = (await search("interstellar", "movie")).json()[0]["id"]
        check("same search twice → same internal id", first == again, (first, again))

        # ----------------------------------------------------------------- details
        start("Title details")
        godfather = (await search("the godfather", "movie")).json()[0]
        breaking = (await search("breaking bad", "series")).json()[0]
        elden = (await search("elden ring", "game")).json()[0]

        t0 = time.perf_counter()
        expect(
            "movie details: runtime + director",
            await api.get(f"/titles/{godfather['id']}", headers=auth),
            200,
            lambda b: b["runtime_minutes"] == 175 and "Francis Ford Coppola" in b["creators"],
        )
        cold_ms = (time.perf_counter() - t0) * 1000
        t0 = time.perf_counter()
        await api.get(f"/titles/{godfather['id']}", headers=auth)
        warm_ms = (time.perf_counter() - t0) * 1000
        check(
            f"details cached (cold {cold_ms:.0f} ms → warm {warm_ms:.0f} ms)",
            # On a database where an earlier run already cached it, both calls are local:
            # then only check the second one is fast too (timing noise is a few ms).
            warm_ms < cold_ms or warm_ms < 100,
            (cold_ms, warm_ms),
        )
        expect(
            "series details: seasons, creators, runtime",
            await api.get(f"/titles/{breaking['id']}", headers=auth),
            200,
            lambda b: (
                b["details"]["number_of_seasons"] == 5
                and "Vince Gilligan" in b["creators"]
                and b["runtime_minutes"]
            ),
        )
        expect(
            "game details: platforms, developer, modes",
            await api.get(f"/titles/{elden['id']}", headers=auth),
            200,
            lambda b: (
                b["platforms"]
                and "FromSoftware" in " ".join(b["creators"])
                and b["details"]["game_modes"]
            ),
        )
        expect(
            "unknown id → 404",
            await api.get("/titles/00000000-0000-0000-0000-000000000000", headers=auth),
            404,
        )
        expect("malformed id → 422", await api.get("/titles/not-a-uuid", headers=auth), 422)

        # ------------------------------------------------------------------- diary
        start("Diary")

        async def log(body: dict, who=auth) -> httpx.Response:
            return await api.post("/entries", json=body, headers=who)

        movie_entry = expect(
            "log movie (default status completed)",
            await log(
                {
                    "title_id": godfather["id"],
                    "finished_on": "2026-12-01",
                    "rating": 10,
                    "review": "Una obra maestra. ¿Qué más decir? 🍝",
                }
            ),
            201,
            lambda b: b["status"] == "completed" and b["title"]["title"] == "The Godfather",
        )
        movie_entry = movie_entry.json()
        game_entry = expect(
            "log game in progress with hours and platform",
            await log(
                {
                    "title_id": elden["id"],
                    "status": "in_progress",
                    "started_on": "2026-11-20",
                    "platform": "PlayStation 5",
                    "hours_played": "63.5",
                }
            ),
            201,
            lambda b: b["hours_played"] == 63.5,
        ).json()
        expect(
            "log series dropped",
            await log({"title_id": breaking["id"], "status": "dropped", "rating": 4}),
            201,
        )
        expect(
            "rewatch = second entry for same title",
            await log({"title_id": godfather["id"], "finished_on": "2026-12-10", "rating": 9}),
            201,
        )
        expect("rating 0 → 422", await log({"title_id": godfather["id"], "rating": 0}), 422)
        expect("rating 11 → 422", await log({"title_id": godfather["id"], "rating": 11}), 422)
        expect("rating 7.5 → 422", await log({"title_id": godfather["id"], "rating": 7.5}), 422)
        expect(
            "finished before started → 422",
            await log(
                {
                    "title_id": godfather["id"],
                    "started_on": "2026-12-10",
                    "finished_on": "2026-12-01",
                }
            ),
            422,
        )
        expect(
            "negative hours → 422", await log({"title_id": elden["id"], "hours_played": "-1"}), 422
        )
        expect(
            "invalid status → 422", await log({"title_id": elden["id"], "status": "watching"}), 422
        )
        expect(
            "invalid date → 422",
            await log({"title_id": elden["id"], "finished_on": "2026-02-30"}),
            422,
        )
        expect(
            "unknown title → 404",
            await log({"title_id": "00000000-0000-0000-0000-000000000000"}),
            404,
        )
        expect(
            "review over 10k chars → 422",
            await log({"title_id": godfather["id"], "review": "x" * 10_001}),
            422,
        )

        # No dates → the entry counts as "today" (when it was logged), so it comes first.
        expect(
            "list: 4 entries by activity date (undated entry = today)",
            await api.get("/entries", headers=auth),
            200,
            lambda b: (
                b["total"] == 4
                and [e["title"]["title"] for e in b["items"][:2]]
                == ["Breaking Bad", "The Godfather"]
                and b["items"][1]["finished_on"] == "2026-12-10"
            ),
        )
        expect(
            "filter type=game",
            await api.get("/entries", params={"type": "game"}, headers=auth),
            200,
            lambda b: b["total"] == 1,
        )
        expect(
            "filter status=dropped",
            await api.get("/entries", params={"status": "dropped"}, headers=auth),
            200,
            lambda b: b["total"] == 1,
        )
        expect(
            "pagination limit=2 offset=2",
            await api.get("/entries", params={"limit": 2, "offset": 2}, headers=auth),
            200,
            lambda b: len(b["items"]) == 2 and b["total"] == 4,
        )
        expect(
            "limit 101 → 422", await api.get("/entries", params={"limit": 101}, headers=auth), 422
        )

        e = f"/entries/{game_entry['id']}"
        expect(
            "PATCH: finish the game",
            await api.patch(
                e,
                json={
                    "status": "completed",
                    "finished_on": "2026-12-15",
                    "rating": 10,
                    "hours_played": "98",
                },
                headers=auth,
            ),
            200,
            lambda b: b["status"] == "completed" and b["platform"] == "PlayStation 5",
        )
        expect(
            "PATCH: null clears rating",
            await api.patch(e, json={"rating": None}, headers=auth),
            200,
            lambda b: b["rating"] is None,
        )
        expect(
            "PATCH: start after finish → 422",
            await api.patch(e, json={"started_on": "2026-12-31"}, headers=auth),
            422,
        )
        expect(
            "PATCH: null status → 422", await api.patch(e, json={"status": None}, headers=auth), 422
        )
        expect(
            "PATCH: empty body changes nothing",
            await api.patch(e, json={}, headers=auth),
            200,
            lambda b: b["status"] == "completed",
        )

        start("Privacy between users")
        m = f"/entries/{movie_entry['id']}"
        expect("other user GET entry → 404", await api.get(m, headers=other_auth), 404)
        expect(
            "other user PATCH entry → 404",
            await api.patch(m, json={"rating": 1}, headers=other_auth),
            404,
        )
        expect("other user DELETE entry → 404", await api.delete(m, headers=other_auth), 404)
        expect(
            "other user's diary is empty",
            await api.get("/entries", headers=other_auth),
            200,
            lambda b: b["total"] == 0,
        )
        expect(
            "entry intact after attempts",
            await api.get(m, headers=auth),
            200,
            lambda b: b["rating"] == 10,
        )

        # --------------------------------------------------------------- watchlist
        start("Watchlist")
        dune = (await search("dune", "movie")).json()[0]
        severance = (await search("severance", "series")).json()[0]
        hades = (await search("hades", "game")).json()[0]
        for title, prio in ((dune, 0), (severance, 5), (hades, 0)):
            expect(
                f"add '{title['title']}' (priority {prio})",
                await api.post(
                    "/watchlist", json={"title_id": title["id"], "priority": prio}, headers=auth
                ),
                201,
            )
        expect(
            "add twice → 409",
            await api.post("/watchlist", json={"title_id": dune["id"]}, headers=auth),
            409,
        )
        expect(
            "priority 101 → 422",
            await api.post(
                "/watchlist", json={"title_id": godfather["id"], "priority": 101}, headers=auth
            ),
            422,
        )
        expect(
            "order: priority desc, then oldest",
            await api.get("/watchlist", headers=auth),
            200,
            lambda b: [i["title"]["id"] for i in b] == [severance["id"], dune["id"], hades["id"]],
        )
        expect(
            "filter type=game",
            await api.get("/watchlist", params={"type": "game"}, headers=auth),
            200,
            lambda b: len(b) == 1,
        )
        expect(
            "PATCH priority + note",
            await api.patch(
                f"/watchlist/{hades['id']}", json={"priority": 9, "note": "Con mando"}, headers=auth
            ),
            200,
            lambda b: b["priority"] == 9 and b["note"] == "Con mando",
        )
        expect(
            "PATCH null priority → 422",
            await api.patch(f"/watchlist/{hades['id']}", json={"priority": None}, headers=auth),
            422,
        )
        expect(
            "other user sees an empty watchlist",
            await api.get("/watchlist", headers=other_auth),
            200,
            lambda b: b == [],
        )
        await log({"title_id": dune["id"], "status": "in_progress"})
        expect(
            "logging Dune removed it from the watchlist",
            await api.get("/watchlist", headers=auth),
            200,
            lambda b: dune["id"] not in [i["title"]["id"] for i in b],
        )
        expect("DELETE → 204", await api.delete(f"/watchlist/{hades['id']}", headers=auth), 204)
        expect(
            "DELETE again → 404", await api.delete(f"/watchlist/{hades['id']}", headers=auth), 404
        )

        # ------------------------------------------------------------------- stats
        start("Stats")
        expect(
            "stats add up",
            await api.get("/stats/me", headers=auth),
            200,
            lambda b: (
                {t["type"]: t for t in b["by_type"]}["movie"]["completed"] == 2
                and {t["type"]: t for t in b["by_type"]}["movie"]["average_rating"] == 9.5
                and {t["type"]: t for t in b["by_type"]}["game"]["hours_played"] == 98
                and b["movie_minutes_watched"] == 350
                and b["watchlist_size"] == 1
            ),
        )
        stats = (await api.get("/stats/me", headers=auth)).json()
        entries = (await api.get("/entries", params={"limit": 100}, headers=auth)).json()["items"]
        rated = sum(1 for e in entries if e["rating"] is not None)
        check(
            "rating_distribution: 1-10, counts add up to the rated entries",
            [r["rating"] for r in stats["rating_distribution"]] == list(range(1, 11))
            and sum(r["count"] for r in stats["rating_distribution"]) == rated,
            stats["rating_distribution"],
        )
        months = stats["completed_by_month"]
        completed = {t["type"]: t["completed"] for t in stats["by_type"]}
        check(
            "completed_by_month: 12 months up to this one, adding up to the completed per type",
            len(months) == 12
            and months[-1]["month"] == time.strftime("%Y-%m")
            and all(sum(m[t] for m in months) == completed[t] for t in ("movie", "series", "game")),
            (months[-1], completed),
        )
        expect(
            "other user's stats are empty",
            await api.get("/stats/me", headers=other_auth),
            200,
            lambda b: b["watchlist_size"] == 0 and all(t["completed"] == 0 for t in b["by_type"]),
        )

        start("Delete")
        expect("DELETE entry → 204", await api.delete(m, headers=auth), 204)
        expect("GET deleted entry → 404", await api.get(m, headers=auth), 404)

        # ---------------------------------------------------------------- discover
        start("Discover (hybrid search, real model; needs scripts/seed_catalog.py)")

        async def discover(q: str, **params) -> httpx.Response:
            return await api.get("/titles/discover", params={"q": q, **params}, headers=auth)

        def found_in(expected: str, k: int):
            return lambda b: expected in [r["title"]["title"] for r in b[:k]]

        expect("no token → 401", await api.get("/titles/discover", params={"q": "mars"}), 401)
        expect("empty q → 422", await discover(""), 422)
        expect("q longer than 300 → 422", await discover("a" * 301), 422)
        expect("limit 51 → 422", await discover("mars", limit=51), 422)
        expect("unknown mode → 422", await discover("mars", mode="magic"), 422)
        expect(
            "by name: 'blade runner'", await discover("blade runner"), 200, top_is_t("Blade Runner")
        )
        expect(
            "by description: stranded astronaut → The Martian in top 5",
            await discover("astronaut stranded alone on mars has to grow food"),
            200,
            found_in("The Martian", 5),
        )
        expect(
            "in Spanish: 'juego relajante de cultivar una granja' → Stardew Valley",
            await discover("juego relajante de cultivar una granja"),
            200,
            top_is_t("Stardew Valley"),
        )
        expect(
            "type=game only returns games",
            await discover("space adventure", type="game", limit=20),
            200,
            lambda b: b and {r["title"]["type"] for r in b} == {"game"},
        )
        expect(
            "mode=keyword: only keyword matches",
            await discover("zelda", mode="keyword"),
            200,
            lambda b: b and all(r["matched_by"] == ["keyword"] for r in b),
        )
        expect(
            "mode=semantic finds descriptions keywords can't",
            await discover("a hacker learns reality is a simulation", mode="semantic"),
            200,
            found_in("The Matrix", 5),
        )
        expect(
            "hybrid: scores descending, title found by both methods first",
            await discover("breaking bad"),
            200,
            lambda b: (
                [r["score"] for r in b] == sorted((r["score"] for r in b), reverse=True)
                and b[0]["matched_by"] == ["keyword", "semantic"]
            ),
        )
        expect(
            "query with operators doesn't break full-text search",
            await discover('"the martian" -arrival & | ! :*'),
            200,
        )
        t0 = time.perf_counter()
        await discover("heist movie with a crew of thieves")
        discover_ms = (time.perf_counter() - t0) * 1000
        check(f"warm discover under 500 ms ({discover_ms:.0f} ms)", discover_ms < 500, discover_ms)

        # A title cached by /titles/search becomes semantically findable once embedded.
        await search("tunic", "game")
        embedded = False
        for _ in range(30):
            r = await discover("tunic", type="game", mode="semantic", limit=5)
            if r.status_code == 200 and found_in("Tunic", 5)(r.json()):
                embedded = True
                break
            await asyncio.sleep(1)
        check("title from /titles/search is embedded in the background", embedded)

        responses = await asyncio.gather(*(discover(q) for q in queries_for_discover))
        codes = [r.status_code for r in responses]
        check(
            "10 simultaneous discover queries all succeed",
            codes.count(200) == 10,
            f"status codes: {codes}",
        )

        # ------------------------------------------------------- home and similar
        start("Home and similar titles")
        mine = {e["title"]["id"] for e in entries} | {
            i["title"]["id"] for i in (await api.get("/watchlist", headers=auth)).json()
        }
        r = expect(
            "GET /home",
            await api.get("/home", headers=auth),
            200,
            lambda b: b["sections"] and all(s["titles"] for s in b["sections"]),
        )
        sections = {s["key"]: s for s in r.json()["sections"]} if r.status_code == 200 else {}
        check(
            "home: in progress, then the watchlist, then picks and popular rows",
            list(sections)[:2] == ["continue", "watchlist"]
            and any(k.startswith("popular:") for k in sections),
            list(sections),
        )
        recommended = {
            t["id"]
            for key, s in sections.items()
            if key not in ("continue", "watchlist")
            for t in s["titles"]
        }
        check(
            "home never recommends what you already logged or saved",
            not recommended & mine,
            recommended & mine,
        )
        check(
            "home titles all have posters",
            all(t["poster_url"] for s in sections.values() for t in s["titles"]),
        )
        expect("/home without token → 401", await api.get("/home"), 401)
        expect(
            "other user's home has no personal rows",
            await api.get("/home", headers=other_auth),
            200,
            lambda b: {s["key"] for s in b["sections"]}.isdisjoint({"continue", "watchlist"}),
        )

        def similar(title_id: str, **params):
            return api.get(f"/titles/{title_id}/similar", params=params, headers=auth)

        expect(
            "similar to Dune: other movies, not itself",
            await similar(dune["id"]),
            200,
            lambda b: (
                b and dune["id"] not in {t["id"] for t in b} and {t["type"] for t in b} == {"movie"}
            ),
        )
        expect("similar limit=5", await similar(dune["id"], limit=5), 200, lambda b: len(b) <= 5)
        expect("similar limit=31 → 422", await similar(dune["id"], limit=31), 422)
        expect(
            "similar to an unknown id → []",
            await similar("00000000-0000-0000-0000-000000000000"),
            200,
            lambda b: b == [],
        )
        expect("similar without token → 401", await api.get(f"/titles/{dune['id']}/similar"), 401)

        # -------------------------------------------------------------- assistant
        # Validation only: a real answer calls Claude, which costs money.
        start("Assistant (validation only, no Claude calls)")

        def chat(messages):
            return api.post("/assistant/chat", json={"messages": messages}, headers=auth)

        expect("chat without token → 401", await api.post("/assistant/chat", json={}), 401)
        expect("no messages → 422", await chat([]), 422)
        expect(
            "last message from the assistant → 422",
            await chat(
                [{"role": "user", "content": "hi"}, {"role": "assistant", "content": "hey"}]
            ),
            422,
        )
        expect(
            "message over 4000 characters → 422",
            await chat([{"role": "user", "content": "a" * 4001}]),
            422,
        )
        expect("31 messages → 422", await chat([{"role": "user", "content": "hi"}] * 31), 422)

        # ------------------------------------------------------------- concurrency
        start("Load")
        queries = [
            "portal",
            "celeste",
            "outer wilds",
            "disco elysium",
            "hades",
            "stardew valley",
            "minecraft",
            "tetris",
            "doom",
            "halo",
        ]
        t0 = time.perf_counter()
        responses = await asyncio.gather(*(search(q, "game") for q in queries))
        burst_ms = (time.perf_counter() - t0) * 1000
        codes = [r.status_code for r in responses]
        check(
            f"10 simultaneous game searches all succeed ({burst_ms:.0f} ms)",
            codes.count(200) == 10,
            f"status codes: {codes}",
        )
        responses = await asyncio.gather(*(search(q) for q in queries[:6]))
        codes = [r.status_code for r in responses]
        check(
            "6 simultaneous all-type searches all succeed",
            codes.count(200) == 6,
            f"status codes: {codes}",
        )

        # ------------------------------------------------------------------ OpenAPI
        start("OpenAPI")
        expect(
            "openapi.json has clean operation ids",
            await api.get("/openapi.json"),
            200,
            lambda b: (
                {
                    "search_titles",
                    "discover_titles",
                    "create_entry",
                    "get_my_stats",
                    "get_home",
                    "similar_titles",
                    "chat",
                }
                <= {op["operationId"] for p in b["paths"].values() for op in p.values()}
            ),
        )

    failed = [r for r in results if not r[2]]
    print(
        f"\n{len(results) - len(failed)}/{len(results)} checks passed  "
        f"(search 'dune' all types: {search_ms:.0f} ms)"
    )
    for sec, name, _, detail in failed:
        print(f"  FAILED [{sec}] {name}: {detail}")
    print(f"Test user: {email}")
    return 1 if failed else 0


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base-url", default="http://127.0.0.1:8000")
    sys.exit(asyncio.run(main(parser.parse_args().base_url)))
