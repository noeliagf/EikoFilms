"""Latency of the main endpoints against a running API, for the README's metrics.

Logs in as the demo account (scripts/seed_demo_user.py), warms each endpoint up, then times
N sequential requests and prints p50 / p95 / mean per endpoint as a Markdown table.

    PYTHONPATH=. uv run python scripts/bench_api.py [--base http://localhost:8000] [-n 50]

Name search goes to TMDB and IGDB, so its numbers include the internet; the rest is local
(PostgreSQL + pgvector, and the embedding model for /titles/discover).
"""

import argparse
import statistics
import time

import httpx

from scripts.seed_demo_user import EMAIL, PASSWORD

DESCRIPTIONS = [
    "astronaut stranded on mars",
    "cozy farming game",
    "heist with a twist",
    "película de animación japonesa",
    "dark fantasy RPG",
]


def percentile(values: list[float], p: float) -> float:
    ordered = sorted(values)
    index = min(len(ordered) - 1, round(p / 100 * (len(ordered) - 1)))
    return ordered[index]


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--base", default="http://localhost:8000")
    parser.add_argument("-n", type=int, default=50)
    args = parser.parse_args()

    with httpx.Client(base_url=args.base, timeout=30) as client:
        token = client.post("/auth/login", json={"email": EMAIL, "password": PASSWORD})
        token.raise_for_status()
        client.headers["Authorization"] = f"Bearer {token.json()['access_token']}"
        title_id = client.get("/watchlist").json()[0]["title"]["id"]

        endpoints = {
            "GET /home": lambda i: client.get("/home"),
            "GET /titles/discover (semantic + full-text)": lambda i: client.get(
                "/titles/discover", params={"q": DESCRIPTIONS[i % len(DESCRIPTIONS)], "limit": 20}
            ),
            "GET /titles/{id}": lambda i: client.get(f"/titles/{title_id}"),
            "GET /titles/{id}/similar": lambda i: client.get(f"/titles/{title_id}/similar"),
            "GET /entries": lambda i: client.get("/entries"),
            "GET /stats/me": lambda i: client.get("/stats/me"),
            "GET /titles/search (TMDB + IGDB)": lambda i: client.get(
                "/titles/search", params={"q": ["dune", "hades", "severance"][i % 3]}
            ),
        }
        rows = []
        for name, call in endpoints.items():
            n = 10 if "TMDB" in name else args.n  # be gentle with the external APIs
            call(0).raise_for_status()  # warm-up: model load, connections, caches
            times = []
            for i in range(n):
                start = time.perf_counter()
                call(i).raise_for_status()
                times.append((time.perf_counter() - start) * 1000)
            rows.append(
                (name, n, percentile(times, 50), percentile(times, 95), statistics.mean(times))
            )

    print("| Endpoint | Requests | p50 | p95 | Mean |")
    print("|---|---:|---:|---:|---:|")
    for name, n, p50, p95, mean in rows:
        print(f"| `{name}` | {n} | {p50:.0f} ms | {p95:.0f} ms | {mean:.0f} ms |")


if __name__ == "__main__":
    main()
