from fastapi import APIRouter

from app.api.deps import CurrentUser, SessionDep
from app.schemas.home import HomeRead, HomeSection
from app.schemas.title import TitleRead
from app.services import recommendations

router = APIRouter(prefix="/home", tags=["home"])


@router.get("")
async def get_home(session: SessionDep, user: CurrentUser) -> HomeRead:
    """The home screen: what you're in the middle of, what's next, titles like the ones you
    loved (by meaning, no LLM involved) and the most popular titles you don't have yet."""
    sections = await recommendations.home(session, user.id)
    return HomeRead(
        sections=[
            HomeSection(
                key=s.key, title=s.title, titles=[TitleRead.model_validate(t) for t in s.titles]
            )
            for s in sections
        ]
    )
