from fastapi import APIRouter

from app.api.deps import ClaudeDep, CurrentUser, EmbedderDep, SessionDep, require_claude
from app.assistant import service
from app.assistant.tools import ToolContext
from app.core.config import get_settings
from app.schemas.assistant import AssistantUsage, ChatRequest, ChatResponse
from app.services import assistant_usage

router = APIRouter(prefix="/assistant", tags=["assistant"])


@router.post("/chat")
async def chat(
    body: ChatRequest,
    session: SessionDep,
    embedder: EmbedderDep,
    claude: ClaudeDep,
    user: CurrentUser,
) -> ChatResponse:
    """Ask about your diary or for recommendations. Claude looks things up with read-only tools
    over your data and the catalog; recommendations are titles from the local catalog."""
    ctx = ToolContext(session=session, embedder=embedder, user_id=user.id)
    return await service.chat(require_claude(claude), get_settings(), ctx, body.messages)


@router.get("/usage")
async def my_usage(session: SessionDep, user: CurrentUser) -> AssistantUsage:
    """How many questions you've asked the assistant, how long they took and what they cost."""
    return await assistant_usage.usage(session, user.id)
