from fastapi import APIRouter

from app.core.deps import DB, CurrentUser, OnboardedUser
from app.domains.profile import service
from app.domains.profile.schemas import (
    FitnessSummaryOut,
    OnboardingIn,
    ProfileOut,
    ProfileUpdate,
)

router = APIRouter(prefix="/profile", tags=["profile"])


@router.put("/onboarding", response_model=FitnessSummaryOut)
async def onboarding(body: OnboardingIn, user: CurrentUser, db: DB):
    """Saves every onboarding answer and returns the generated initial fitness profile."""
    profile = await service.complete_onboarding(db, user, body)
    return service.fitness_summary(profile)


@router.get("", response_model=ProfileOut)
async def get_profile(user: OnboardedUser, db: DB):
    return await service.get_profile(db, user.id)


@router.patch("", response_model=ProfileOut)
async def patch_profile(body: ProfileUpdate, user: OnboardedUser, db: DB):
    return await service.update_profile(db, user.id, body)


@router.get("/summary", response_model=FitnessSummaryOut)
async def summary(user: OnboardedUser, db: DB):
    return service.fitness_summary(await service.get_profile(db, user.id))
