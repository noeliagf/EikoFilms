"""Phase 7: every question to the assistant leaves a log row with tokens, latency and cost."""

from decimal import Decimal
from types import SimpleNamespace

import anthropic
import httpx2
from sqlalchemy import select

from app.assistant import pricing
from app.models import AssistantLog
from tests.fakes import FakeClaude, answer, tool_calls


def _usage(input=0, output=0, cache_read=0, cache_write=0, model="claude-opus-5-5"):
    """Adds what the real API sends with each response: the model and its token counts."""

    def stamp(response):
        response.model = model
        response.usage = SimpleNamespace(
            input_tokens=input,
            output_tokens=output,
            cache_read_input_tokens=cache_read,
            cache_creation_input_tokens=cache_write,
        )
        return response

    return stamp


async def ask(client, auth, status=200):
    response = await client.post(
        "/assistant/chat", json={"messages": [{"role": "user", "content": "hi"}]}, headers=auth
    )
    assert response.status_code == status, response.text
    return response


async def logs(session_factory) -> list[AssistantLog]:
    async with session_factory() as session:
        return list(await session.scalars(select(AssistantLog).order_by(AssistantLog.created_at)))


def test_cost_follows_the_price_list():
    # 1M of each kind on Opus 5.5: 4 + 20 + 0.20 + 5 (cache writes cost 1.25x input).
    assert pricing.cost("claude-opus-5-5", 10**6, 10**6, 10**6, 10**6) == Decimal("29.2")
    assert pricing.cost("claude-opus-5-5", 1200, 300, 0, 0) == Decimal("0.0108")
    assert pricing.cost("a-model-with-no-price", 1, 1, 0, 0) is None


async def test_an_answer_is_logged_with_its_tokens_and_cost(
    client, auth, claude: FakeClaude, session_factory
):
    claude.script = [
        _usage(input=2000, output=150, cache_write=3000)(tool_calls(("get_my_stats", {}))),
        _usage(input=50, output=400, cache_read=5000)(answer("Here you go.")),
    ]
    await ask(client, auth)
    [log] = await logs(session_factory)
    assert log.outcome == "answered"
    assert (log.steps, log.tool_calls) == (2, 1)
    assert (log.input_tokens, log.output_tokens) == (2050, 550)
    assert (log.cache_read_tokens, log.cache_write_tokens) == (5000, 3000)
    assert log.model == "claude-opus-5-5"
    expected = pricing.cost("claude-opus-5-5", 2050, 550, 5000, 3000)
    assert log.cost_usd == expected
    assert log.latency_ms >= 0


async def test_refusals_and_failures_are_logged_too(client, auth, claude, session_factory):
    request = httpx2.Request("POST", "https://api.anthropic.com/v1/messages")
    claude.script = [
        _usage(input=100)(SimpleNamespace(stop_reason="refusal", content=[])),
        anthropic.APIConnectionError(request=request),
        _usage(input=100, output=16000)(answer("cut", stop_reason="max_tokens")),
    ]
    await ask(client, auth)
    await ask(client, auth, status=503)
    await ask(client, auth, status=503)
    rows = await logs(session_factory)
    assert [r.outcome for r in rows] == ["refused", "error", "error"]
    assert [r.steps for r in rows] == [1, 0, 1]
    assert rows[1].cost_usd == 0  # nothing reached Claude
    assert rows[2].output_tokens == 16000  # a failed answer still cost its tokens


async def test_a_fallback_model_is_recorded(client, auth, claude, session_factory):
    claude.script = [
        _usage(input=10, model="claude-opus-5-5")(tool_calls(("get_my_stats", {}))),
        _usage(input=10, model="claude-opus-4-8")(answer("Done.")),
    ]
    await ask(client, auth)
    [log] = await logs(session_factory)
    assert log.model == "claude-opus-5-5,claude-opus-4-8"
    assert log.cost_usd == pricing.cost("claude-opus-5-5", 10, 0, 0, 0) + pricing.cost(
        "claude-opus-4-8", 10, 0, 0, 0
    )


async def test_an_unknown_price_leaves_the_cost_empty(client, auth, claude, session_factory):
    claude.script = [_usage(input=10, model="claude-from-the-future")(answer("Hi."))]
    await ask(client, auth)
    [log] = await logs(session_factory)
    assert log.cost_usd is None


async def test_usage_endpoint(client, auth, other_auth, claude):
    empty = (await client.get("/assistant/usage", headers=auth)).json()
    assert empty["questions"] == 0
    assert empty["average_latency_ms"] is None
    assert empty["average_cost_usd"] is None
    assert empty["total_cost_usd"] == 0

    claude.script = [
        _usage(input=1000, output=100)(answer("A")),
        _usage(input=3000, output=300)(answer("B")),
        _usage(input=5, model="claude-from-the-future")(answer("C")),
    ]
    await ask(client, auth)
    await ask(client, auth)
    await ask(client, other_auth)  # someone else's question isn't counted

    mine = (await client.get("/assistant/usage", headers=auth)).json()
    assert mine["questions"] == 2
    assert mine["answered"] == 2
    assert (mine["input_tokens"], mine["output_tokens"]) == (4000, 400)
    a = pricing.cost("claude-opus-5-5", 1000, 100, 0, 0)
    b = pricing.cost("claude-opus-5-5", 3000, 300, 0, 0)
    assert mine["total_cost_usd"] == float(a + b)
    assert mine["average_cost_usd"] == float((a + b) / 2)
    assert mine["p95_latency_ms"] is not None

    theirs = (await client.get("/assistant/usage", headers=other_auth)).json()
    assert theirs["questions"] == 1
    assert theirs["total_cost_usd"] == 0  # its model has no known price
    assert theirs["average_cost_usd"] is None


async def test_usage_requires_login(client):
    assert (await client.get("/assistant/usage")).status_code == 401
