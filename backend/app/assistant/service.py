"""The tool-calling loop.

1. Send the conversation, the tools and the answer schema to Claude.
2. If Claude asks for tools (stop_reason "tool_use"), run them here and send the results back.
3. Repeat until Claude gives its final answer (stop_reason "end_turn"): JSON with the reply and
   the recommended title ids, which are checked against the database before returning.
"""

import json
import logging
import uuid
from datetime import date
from typing import Any

import anthropic
from pydantic import BaseModel, ValidationError
from sqlalchemy import select

from app.assistant.prompts import ANSWER_SCHEMA, SYSTEM_PROMPT
from app.assistant.tools import HANDLERS, TOOL_SCHEMAS, ToolContext, ToolInputError
from app.core.config import Settings
from app.models import Title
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
    # Earlier turns go back as plain text. That's allowed with thinking models: dropping all
    # earlier thinking keeps the conversation valid. Within this question, Claude's turns are
    # appended whole (thinking and tool_use blocks included), never edited.
    # A client that cut an old conversation to the last 30 messages can start it with a reply:
    # drop those, so Claude sees it open with the user. The last message is the user's (checked
    # by ChatRequest), so something is always left.
    while history[0].role == "assistant":
        history = history[1:]
    messages: list[dict[str, Any]] = [{"role": m.role, "content": m.content} for m in history]
    trace: list[ToolCall] = []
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
