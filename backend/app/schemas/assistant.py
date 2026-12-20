from typing import Any, Literal

from pydantic import BaseModel, Field, model_validator

from app.schemas.title import TitleRead


class ChatMessage(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(min_length=1, max_length=4000)


class ChatRequest(BaseModel):
    """The conversation so far, oldest first. The client keeps it: the API is stateless."""

    messages: list[ChatMessage] = Field(min_length=1, max_length=30)

    @model_validator(mode="after")
    def _ends_with_the_user(self) -> "ChatRequest":
        if self.messages[-1].role != "user":
            raise ValueError("the last message must come from the user")
        return self


class Recommendation(BaseModel):
    title: TitleRead
    reason: str


class ToolCall(BaseModel):
    """What the assistant looked up, in order: shows how it reached its answer."""

    name: str
    input: dict[str, Any]
    is_error: bool = False


class ChatResponse(BaseModel):
    reply: str
    recommendations: list[Recommendation]
    tool_calls: list[ToolCall]


class AssistantUsage(BaseModel):
    """Your questions to the assistant so far, from assistant_logs."""

    questions: int
    answered: int
    average_latency_ms: int | None
    p95_latency_ms: int | None
    input_tokens: int
    output_tokens: int
    cache_read_tokens: int
    total_cost_usd: float
    average_cost_usd: float | None = Field(
        description="Per question, over the questions whose model has a known price."
    )
