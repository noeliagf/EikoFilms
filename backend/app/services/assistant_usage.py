import uuid

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import AssistantLog
from app.schemas.assistant import AssistantUsage


async def usage(session: AsyncSession, user_id: uuid.UUID | None = None) -> AssistantUsage:
    """One user's usage, or everyone's (user_id None: for the metrics script)."""
    log = AssistantLog
    query = select(
        func.count(),
        func.count().filter(log.outcome == "answered"),
        func.avg(log.latency_ms),
        func.percentile_cont(0.95).within_group(log.latency_ms),
        func.coalesce(func.sum(log.input_tokens), 0),
        func.coalesce(func.sum(log.output_tokens), 0),
        func.coalesce(func.sum(log.cache_read_tokens), 0),
        func.coalesce(func.sum(log.cost_usd), 0),
        func.avg(log.cost_usd),
    )
    if user_id is not None:
        query = query.where(log.user_id == user_id)
    row = (await session.execute(query)).one()
    questions, answered, avg_ms, p95_ms, input_t, output_t, cached_t, total, avg_cost = row
    return AssistantUsage(
        questions=questions,
        answered=answered,
        average_latency_ms=None if avg_ms is None else round(avg_ms),
        p95_latency_ms=None if p95_ms is None else round(p95_ms),
        input_tokens=input_t,
        output_tokens=output_t,
        cache_read_tokens=cached_t,
        total_cost_usd=float(total),
        average_cost_usd=None if avg_cost is None else round(float(avg_cost), 6),
    )
