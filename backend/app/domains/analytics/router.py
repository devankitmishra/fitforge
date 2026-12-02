import calendar
from datetime import date, timedelta
from typing import Literal

from fastapi import APIRouter, Query

from app.core.deps import DB, OnboardedUser
from app.core.errors import AppError
from app.domains.analytics import service
from app.domains.budget.engine import week_start

router = APIRouter(tags=["analytics"])


def _period(kind: str, anchor: date) -> tuple[date, date]:
    if kind == "week":
        s = week_start(anchor)
        return s, s + timedelta(days=6)
    s = anchor.replace(day=1)
    return s, s.replace(day=calendar.monthrange(s.year, s.month)[1])


@router.get("/dashboard")
async def dashboard(user: OnboardedUser, db: DB, today: date | None = None):
    return await service.dashboard(db, user.id, today or date.today())


@router.get("/reports")
async def report(user: OnboardedUser, db: DB, period: Literal["week", "month"] = "week", anchor: date | None = None):
    start, end = _period(period, anchor or date.today())
    return await service.period_report(db, user.id, start, min(end, date.today()))


@router.get("/reports/compare")
async def compare(
    user: OnboardedUser, db: DB,
    a_start: date = Query(...), a_end: date = Query(...), b_start: date = Query(...), b_end: date = Query(...),
):
    for s, e in ((a_start, a_end), (b_start, b_end)):
        if s > e or (e - s).days > 366:
            raise AppError("Each period must be a valid range of at most a year", "invalid_period", 422)
    a = await service.period_report(db, user.id, a_start, a_end)
    b = await service.period_report(db, user.id, b_start, b_end)

    def delta(x, y):
        return round(y - x, 1) if x is not None and y is not None else None

    return {
        "a": a, "b": b,
        "delta": {
            "avg_kcal": delta(a["nutrition"]["avg_kcal"], b["nutrition"]["avg_kcal"]),
            "avg_protein_g": delta(a["nutrition"]["avg_protein_g"], b["nutrition"]["avg_protein_g"]),
            "sessions": delta(a["training"]["sessions"], b["training"]["sessions"]),
            "consistency_pct": delta(a["training"]["consistency_pct"], b["training"]["consistency_pct"]),
            "cardio_minutes": delta(a["cardio"]["minutes"], b["cardio"]["minutes"]),
            "avg_steps": delta(a["steps"]["avg"], b["steps"]["avg"]),
            "weight_change_kg": delta(a["weight"]["change_kg"], b["weight"]["change_kg"]),
        },
    }


@router.get("/insights/weight-trend")
async def weight_trend(user: OnboardedUser, db: DB, days: int = Query(28, ge=7, le=365)):
    return await service.weight_trend(db, user.id, days)


@router.get("/insights/plateau")
async def plateau(user: OnboardedUser, db: DB):
    return await service.plateau_insights(db, user.id)
