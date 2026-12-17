"""Hybrid search over the local catalog: keyword (PostgreSQL full-text) + semantic (pgvector).

Keyword search is precise for names ("blade runner") but blind to meaning; semantic search
understands "a lonely astronaut stranded on Mars" (or the same in Spanish) but can miss an
exact name. Each produces a ranking; Reciprocal Rank Fusion merges them.
"""

import uuid
from collections import defaultdict
from dataclasses import dataclass
from enum import StrEnum

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.embeddings import Embedder
from app.models import Title, TitleType

# How many candidates each method contributes before fusion.
CANDIDATES = 50
# RRF constant from the original paper (Cormack et al., 2009): dampens the weight of
# the very first ranks so one method can't dominate.
RRF_K = 60


class SearchMode(StrEnum):
    HYBRID = "hybrid"
    SEMANTIC = "semantic"
    KEYWORD = "keyword"


class SearchMethod(StrEnum):
    KEYWORD = "keyword"
    SEMANTIC = "semantic"


@dataclass
class Hit:
    title: Title
    score: float
    matched_by: list[SearchMethod]


def reciprocal_rank_fusion(
    rankings: dict[SearchMethod, list[uuid.UUID]], k: int = RRF_K
) -> list[tuple[uuid.UUID, float, list[SearchMethod]]]:
    """score(d) = sum over rankings of 1 / (k + rank of d), with ranks starting at 1.

    Only positions matter, not raw scores, so a cosine distance and a ts_rank
    (which live on different scales) can be combined without calibration.
    """
    scores: dict[uuid.UUID, float] = defaultdict(float)
    sources: dict[uuid.UUID, list[SearchMethod]] = defaultdict(list)
    for method, ids in rankings.items():
        for rank, title_id in enumerate(ids, start=1):
            scores[title_id] += 1 / (k + rank)
            sources[title_id].append(method)
    ordered = sorted(scores, key=lambda i: scores[i], reverse=True)
    return [(i, scores[i], sources[i]) for i in ordered]


async def keyword_ranking(
    session: AsyncSession, query: str, type: TitleType | None, limit: int = CANDIDATES
) -> list[uuid.UUID]:
    # websearch_to_tsquery accepts what people type: quotes, "or", -exclusions.
    tsquery = func.websearch_to_tsquery("english", query)
    stmt = (
        select(Title.id)
        .where(Title.search_vector.op("@@")(tsquery))
        .order_by(func.ts_rank_cd(Title.search_vector, tsquery).desc(), Title.id)
        .limit(limit)
    )
    if type:
        stmt = stmt.where(Title.type == type)
    return list(await session.scalars(stmt))


async def semantic_ranking(
    session: AsyncSession, vector: list[float], type: TitleType | None, limit: int = CANDIDATES
) -> list[uuid.UUID]:
    stmt = (
        select(Title.id)
        .where(Title.embedding.is_not(None))
        .order_by(Title.embedding.cosine_distance(vector), Title.id)
        .limit(limit)
    )
    if type:
        stmt = stmt.where(Title.type == type)
    return list(await session.scalars(stmt))


async def discover(
    session: AsyncSession,
    embedder: Embedder,
    query: str,
    type: TitleType | None = None,
    mode: SearchMode = SearchMode.HYBRID,
    limit: int = 10,
) -> list[Hit]:
    rankings: dict[SearchMethod, list[uuid.UUID]] = {}
    if mode in (SearchMode.HYBRID, SearchMode.KEYWORD):
        rankings[SearchMethod.KEYWORD] = await keyword_ranking(session, query, type)
    if mode in (SearchMode.HYBRID, SearchMode.SEMANTIC):
        vector = await embedder.embed_query(query)
        rankings[SearchMethod.SEMANTIC] = await semantic_ranking(session, vector, type)

    fused = reciprocal_rank_fusion(rankings)[:limit]
    titles = {
        t.id: t
        for t in await session.scalars(select(Title).where(Title.id.in_([i for i, _, _ in fused])))
    }
    return [Hit(titles[i], score, methods) for i, score, methods in fused]
