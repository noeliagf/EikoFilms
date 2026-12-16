from fastapi import APIRouter

from app.api.deps import CurrentUser, SessionDep
from app.schemas.stats import StatsRead
from app.services import stats as stats_service

router = APIRouter(prefix="/stats", tags=["stats"])


@router.get("/me")
async def get_my_stats(session: SessionDep, user: CurrentUser) -> StatsRead:
    return await stats_service.get_stats(session, user.id)
