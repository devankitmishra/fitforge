import calendar
from datetime import date, timedelta

from fastapi import APIRouter, Query
from pydantic import BaseModel, Field

from app.core.deps import DB, OnboardedUser
from app.core.errors import AppError
from app.domains.budget.engine import period_overview, week_start, weekly_budget
from app.domains.nutrition.service import daily_totals
from app.domains.profile.service import get_profile, targets_for

router = APIRouter(prefix="/budget", tags=["budget"])


class PlanEventIn(BaseModel):
    day: date
    expected_kcal: int = Field(ge=0, le=8000)


async def _week(db, user_id: int, today: date, planned: dict | None = None) -> dict:
    t = targets_for(await get_profile(db, user_id))
    start = week_start(today)
    totals = await daily_totals(db, user_id, start, start + timedelta(days=6))
    return weekly_budget(
        daily_target=t.calorie_target, floor=t.calorie_floor, today=today,
        consumed={d: v["kcal"] for d, v in totals.items()},
        social={d for d, v in totals.items() if v["social"]}, planned=planned,
    )


@router.get("/week")
async def week(user: OnboardedUser, db: DB, today: date | None = None):
    return await _week(db, user.id, today or date.today())


@router.post("/week/simulate")
async def simulate_event(body: PlanEventIn, user: OnboardedUser, db: DB, today: date | None = None):
    """'I have a wedding on Saturday, expect ~2,800 kcal' -> how should the other days look?"""
    today = today or date.today()
    if body.day < today or week_start(body.day) != week_start(today):
        raise AppError("Pick a day later this week", "invalid_day", 422)
    return await _week(db, user.id, today, planned={body.day: body.expected_kcal})


@router.get("/month")
async def month(user: OnboardedUser, db: DB, month: str = Query(pattern=r"^\d{4}-(0[1-9]|1[0-2])$")):
    y, m = map(int, month.split("-"))
    start, end = date(y, m, 1), date(y, m, calendar.monthrange(y, m)[1])
    t = targets_for(await get_profile(db, user.id))
    totals = await daily_totals(db, user.id, start, end)
    return period_overview(
        start=start, end=end, daily_target=t.calorie_target, tdee=t.tdee,
        consumed={d: v["kcal"] for d, v in totals.items()}, social={d for d, v in totals.items() if v["social"]},
    )
