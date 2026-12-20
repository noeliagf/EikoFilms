"""The tool-calling loop.

1. Send the conversation, the tools and the answer schema to Claude.
2. If Claude asks for tools (stop_reason "tool_use"), run them here and send the results back.
3. Repeat until Claude gives its final answer (stop_reason "end_turn"): JSON with the reply and
   the recommended title ids, which are checked against the database before returning.

Every question, answered or not, leaves a row in assistant_logs: tokens, latency and cost.
"""

import json
import logging
import time
import uuid
from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal
from typing import Any

import anthropic
from pydantic import BaseModel, ValidationError
from sqlalchemy import select

from app.assistant import pricing
from app.assistant.prompts import ANSWER_SCHEMA, SYSTEM_PROMPT
from app.assistant.tools import HANDLERS, TOOL_SCHEMAS, ToolContext, ToolInputError
from app.core.config import Settings
from app.models import AssistantLog, Title
from app.schemas.assistant import ChatMessage, ChatResponse, Recommendation, ToolCall
from app.schemas.title import TitleRead
from app.services.errors import DomainError

logger = logging.getLogger(__name__)

MAX_STEPS = 8  # model calls per question: enough for a few rounds of lookups
MAX_RECOMMENDATIONS = 5
REFUSAL_REPLY = "Sorry, I can't help with that request."


class AssistantUnavailableError(DomainError):
    """Claude can't be reached or isn't configured. Mapped to 503."""


class _Answer(BaseModel):
    class _Rec(BaseModel):
        title_id: str
        reason: str

    reply: str
    recommendations: list[_Rec]


@dataclass
class _Usage:
    """What one question used, added up over every call to Claude."""

    models: list[str] = field(default_factory=list)
    steps: int = 0
    input_tokens: int = 0
    output_tokens: int = 0
    cache_read_tokens: int = 0
    cache_write_tokens: int = 0
    cost_usd: Decimal | None = Decimal(0)

    def add(self, response: Any, requested_model: str) -> None:
        self.steps += 1
        model = getattr(response, "model", None) or requested_model
        if model not in self.models:
            self.models.append(model)
        usage = getattr(response, "usage", None)
        counts = [
            getattr(usage, name, None) or 0
            for name in (
                "input_tokens",
                "output_tokens",
                "cache_read_input_tokens",
                "cache_creation_input_tokens",
            )
        ]
        self.input_tokens += counts[0]
        self.output_tokens += counts[1]
        self.cache_read_tokens += counts[2]
        self.cache_write_tokens += counts[3]
        step_cost = pricing.cost(model, *counts)
        if step_cost is None:
            logger.warning("No price for model %s: the question's cost is left unknown", model)
        self.cost_usd = (
            None if self.cost_usd is None or step_cost is None else self.cost_usd + step_cost
        )


def _text_of(content) -> str:
    return "".join(b.text for b in content if b.type == "text")


async def _run_tool(name: str, args: dict[str, Any], ctx: ToolContext) -> tuple[str, bool]:
    """Returns (JSON result, is_error). A failing tool is reported to Claude, never raised."""
    handler = HANDLERS.get(name)
    if handler is None:
        return json.dumps({"error": f"Unknown tool {name}"}), True
    try:
        return json.dumps(await handler(ctx, **args), ensure_ascii=False, default=str), False
    except (ToolInputError, TypeError, ValueError) as exc:
        return json.dumps({"error": str(exc)}), True


async def _recommendations(answer: _Answer, ctx: ToolContext) -> list[Recommendation]:
    """Keep only titles a tool actually showed Claude: an invented id never reaches the user."""
    wanted: list[tuple[uuid.UUID, str]] = []
    for rec in answer.recommendations:
        try:
            title_id = uuid.UUID(rec.title_id)
        except ValueError:
            logger.warning("Assistant recommended a malformed id: %r", rec.title_id)
            continue
        if title_id not in ctx.seen_title_ids:
            logger.warning("Assistant recommended a title no tool returned: %s", title_id)
            continue
        if title_id not in {t for t, _ in wanted}:
            wanted.append((title_id, rec.reason))
    wanted = wanted[:MAX_RECOMMENDATIONS]
    titles = {
        t.id: t
        for t in await ctx.session.scalars(
            select(Title).where(Title.id.in_([t for t, _ in wanted]))
        )
    }
    return [
        Recommendation(title=TitleRead.model_validate(titles[t]), reason=reason)
        for t, reason in wanted
        if t in titles
    ]


async def chat(
    claude: Any,  # anthropic.AsyncAnthropic, or a fake with the same .beta.messages.create
    settings: Settings,
    ctx: ToolContext,
    history: list[ChatMessage],
) -> ChatResponse:
    usage, trace = _Usage(), []
    outcome = "error"
    started = time.perf_counter()
    try:
        response = await _answer(claude, settings, ctx, history, usage, trace)
        outcome = "refused" if response.reply == REFUSAL_REPLY else "answered"
        return response
    finally:
        await _log(ctx, settings, usage, len(trace), outcome, time.perf_counter() - started)


async def _log(
    ctx: ToolContext,
    settings: Settings,
    usage: _Usage,
    tool_calls: int,
    outcome: str,
    seconds: float,
) -> None:
    """Saved even when the question failed: a failure still cost tokens and time. A logging
    problem is never the user's problem, so it's reported and swallowed."""
    try:
        ctx.session.add(
            AssistantLog(
                user_id=ctx.user_id,
                model=",".join(usage.models) or settings.assistant_model,
                outcome=outcome,
                steps=usage.steps,
                tool_calls=tool_calls,
                input_tokens=usage.input_tokens,
                output_tokens=usage.output_tokens,
                cache_read_tokens=usage.cache_read_tokens,
                cache_write_tokens=usage.cache_write_tokens,
                latency_ms=round(seconds * 1000),
                cost_usd=usage.cost_usd if usage.steps else Decimal(0),
            )
        )
        await ctx.session.commit()
    except Exception:
        logger.exception("Could not save the assistant log")
        await ctx.session.rollback()


async def _answer(
    claude: Any,
    settings: Settings,
    ctx: ToolContext,
    history: list[ChatMessage],
    usage: _Usage,
    trace: list[ToolCall],
) -> ChatResponse:
    # Earlier turns go back as plain text. That's allowed with thinking models: dropping all
    # earlier thinking keeps the conversation valid. Within this question, Claude's turns are
    # appended whole (thinking and tool_use blocks included), never edited.
    # A client that cut an old conversation to the last 30 messages can start it with a reply:
    # drop those, so Claude sees it open with the user. The last message is the user's (checked
    # by ChatRequest), so something is always left.
    while history[0].role == "assistant":
        history = history[1:]
    messages: list[dict[str, Any]] = [{"role": m.role, "content": m.content} for m in history]
    # Stable bytes first (tools, then system): they're cached between requests.
    system = f"{SYSTEM_PROMPT}\n\nToday is {date.today().isoformat()}."

    for _ in range(MAX_STEPS):
        try:
            response = await claude.beta.messages.create(
                model=settings.assistant_model,
                max_tokens=16000,
                system=system,
                tools=TOOL_SCHEMAS,
                messages=messages,
                output_config={
                    "effort": settings.assistant_effort,
                    "format": {"type": "json_schema", "schema": ANSWER_SCHEMA},
                },
                cache_control={"type": "ephemeral"},
                # If a safety classifier declines, the API retries on a fallback model.
                betas=["server-side-fallback-2026-07-01"],
                fallbacks="default",
            )
        except anthropic.AuthenticationError as exc:
            raise AssistantUnavailableError("The assistant is not configured") from exc
        except (anthropic.APIConnectionError, anthropic.APIStatusError) as exc:
            logger.error("Claude request failed: %s", exc)
            raise AssistantUnavailableError("The assistant is temporarily unavailable") from exc
        usage.add(response, settings.assistant_model)

        if response.stop_reason == "refusal":
            return ChatResponse(reply=REFUSAL_REPLY, recommendations=[], tool_calls=trace)

        if response.stop_reason == "tool_use":
            messages.append({"role": "assistant", "content": response.content})
            results = []
            for block in response.content:
                if block.type != "tool_use":
                    continue
                # One session per request: run tools one after another, not concurrently.
                output, is_error = await _run_tool(block.name, block.input, ctx)
                trace.append(ToolCall(name=block.name, input=block.input, is_error=is_error))
                results.append(
                    {
                        "type": "tool_result",
                        "tool_use_id": block.id,
                        "content": output,
                        "is_error": is_error,
                    }
                )
            # All results in one message, so Claude keeps making parallel calls.
            messages.append({"role": "user", "content": results})
            continue

        if response.stop_reason == "end_turn":
            try:
                answer = _Answer.model_validate_json(_text_of(response.content))
            except ValidationError as exc:
                logger.error("Assistant answer is not valid JSON: %s", exc)
                raise AssistantUnavailableError("The assistant gave an invalid answer") from exc
            return ChatResponse(
                reply=answer.reply,
                recommendations=await _recommendations(answer, ctx),
                tool_calls=trace,
            )

        # max_tokens and anything unexpected: the JSON would be cut short.
        logger.error("Unexpected stop reason from Claude: %s", response.stop_reason)
        raise AssistantUnavailableError("The assistant could not finish its answer")

    raise AssistantUnavailableError("The assistant took too many steps to answer")
