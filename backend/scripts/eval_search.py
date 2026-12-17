"""Measure search quality on evals/search/queries.jsonl, for each search mode.

Needs a seeded catalog (scripts/seed_catalog.py). Writes a report to
evals/search/results/<model>.md and prints the summary table.

    uv run python scripts/eval_search.py

Metrics, per query, over the top 10 results:
- Hit@1: the first result is an expected title.
- Recall@k: share of the expected titles found in the top k.
- MRR (mean reciprocal rank): 1 / position of the first expected title (0 if absent).
  1.0 = always first, 0.5 = always second... It rewards ranking the answer high.
"""

import asyncio
import re
import time
import uuid
from collections import defaultdict
from collections.abc import Sequence
from dataclasses import dataclass, field
from datetime import date

from app.core.config import get_settings
from app.db.session import SessionLocal
from app.embeddings import FastEmbedEmbedder
from app.services.search import SearchMode, discover
from scripts.search_eval_set import QUERIES_FILE, find_target, load_queries

TOP_K = 10
RESULTS_DIR = QUERIES_FILE.parent / "results"


def reciprocal_rank(ranked: Sequence[uuid.UUID], relevant: set[uuid.UUID]) -> float:
    return next((1 / rank for rank, i in enumerate(ranked, start=1) if i in relevant), 0.0)


def recall_at(ranked: Sequence[uuid.UUID], relevant: set[uuid.UUID], k: int) -> float:
    return len(relevant & set(ranked[:k])) / len(relevant) if relevant else 0.0


@dataclass
class Scores:
    hit1: list[float] = field(default_factory=list)
    recall5: list[float] = field(default_factory=list)
    recall10: list[float] = field(default_factory=list)
    rr: list[float] = field(default_factory=list)

    def add(self, ranked: Sequence[uuid.UUID], relevant: set[uuid.UUID]) -> None:
        self.hit1.append(float(bool(ranked) and ranked[0] in relevant))
        self.recall5.append(recall_at(ranked, relevant, 5))
        self.recall10.append(recall_at(ranked, relevant, 10))
        self.rr.append(reciprocal_rank(ranked, relevant))

    def row(self) -> list[str]:
        mean = lambda xs: sum(xs) / len(xs) if xs else 0.0  # noqa: E731
        return [f"{mean(x):.2f}" for x in (self.hit1, self.recall5, self.recall10, self.rr)]


def table(headers: list[str], rows: list[list[str]]) -> str:
    lines = ["| " + " | ".join(headers) + " |", "|" + "---|" * len(headers)]
    lines += ["| " + " | ".join(r) + " |" for r in rows]
    return "\n".join(lines)


async def main() -> None:
    settings = get_settings()
    embedder = FastEmbedEmbedder(settings.embedding_model, settings.embedding_cache_dir)
    queries = load_queries()
    scores: dict[SearchMode, dict[str, Scores]] = defaultdict(lambda: defaultdict(Scores))
    latency: dict[SearchMode, list[float]] = defaultdict(list)
    misses: list[str] = []

    async with SessionLocal() as session:
        await embedder.embed_query("warm up")  # load the model outside the timings
        for q in queries:
            relevant = set()
            for target in q.expected:
                title = await find_target(session, target)
                if title is None:
                    raise SystemExit(f"{target} is not in the catalog: run seed_catalog.py")
                relevant.add(title.id)
            for mode in SearchMode:
                start = time.perf_counter()
                hits = await discover(session, embedder, q.query, None, mode, TOP_K)
                latency[mode].append(time.perf_counter() - start)
                ranked = [h.title.id for h in hits]
                scores[mode][q.kind].add(ranked, relevant)
                scores[mode]["all"].add(ranked, relevant)
                if mode is SearchMode.HYBRID and not relevant & set(ranked):
                    got = ", ".join(h.title.title for h in hits[:3]) or "nothing"
                    misses.append(f'- [{q.kind}] "{q.query}" → got {got}')

    headers = ["Mode", "Hit@1", "Recall@5", "Recall@10", "MRR", "ms/query"]
    overall = [
        [m.value, *scores[m]["all"].row(), f"{1000 * sum(latency[m]) / len(latency[m]):.0f}"]
        for m in SearchMode
    ]
    kinds = sorted({q.kind for q in queries})
    by_kind = [[m.value, k, *scores[m][k].row()] for k in kinds for m in SearchMode]

    report = "\n\n".join(
        [
            f"# Search evaluation — {embedder.model_name}",
            f"{date.today()} · {len(queries)} queries · top {TOP_K} · "
            f"catalog seeded with scripts/seed_catalog.py",
            "## Overall",
            table(headers, overall),
            "## By kind of query",
            table(["Mode", "Kind", "Hit@1", "Recall@5", "Recall@10", "MRR"], by_kind),
            "## Hybrid misses (expected title not in the top 10)",
            "\n".join(misses) or "None.",
        ]
    )
    RESULTS_DIR.mkdir(exist_ok=True)
    out = RESULTS_DIR / f"{re.sub(r'[^a-zA-Z0-9.-]+', '_', embedder.model_name)}.md"
    out.write_text(report + "\n")
    print(table(headers, overall))
    print(f"\nReport: {out}")


if __name__ == "__main__":
    asyncio.run(main())
