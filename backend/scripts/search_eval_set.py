"""The search evaluation set (evals/search/queries.jsonl) and how to find its titles."""

import json
import re
import unicodedata
from dataclasses import dataclass
from pathlib import Path

from sqlalchemy import extract, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Title, TitleType

QUERIES_FILE = Path(__file__).resolve().parents[2] / "evals" / "search" / "queries.jsonl"


@dataclass(frozen=True)
class Target:
    type: TitleType
    title: str
    year: int


@dataclass(frozen=True)
class EvalQuery:
    query: str
    kind: str  # name | description | spanish
    expected: tuple[Target, ...]


def load_queries(path: Path = QUERIES_FILE) -> list[EvalQuery]:
    queries = []
    for line in path.read_text().splitlines():
        if line.strip():
            row = json.loads(line)
            targets = tuple(
                Target(TitleType(t["type"]), t["title"], t["year"]) for t in row["expected"]
            )
            queries.append(EvalQuery(row["query"], row["kind"], targets))
    return queries


def normalize(text: str) -> str:
    """'Harry Potter and the Philosopher’s Stone' == 'harry potter and the philosophers stone'."""
    text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", " ", text.lower().replace("'", "")).strip()


async def find_target(session: AsyncSession, target: Target) -> Title | None:
    """The cached title for a target: same type and name, released within a year of it."""
    candidates = await session.scalars(
        select(Title).where(
            Title.type == target.type,
            extract("year", Title.release_date).between(target.year - 1, target.year + 1),
        )
    )
    wanted = normalize(target.title)
    return next((t for t in candidates if normalize(t.title) == wanted), None)
