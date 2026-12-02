from datetime import date, timedelta

from fastapi import APIRouter, Query
from sqlalchemy import delete, select

from app.core.deps import DB, OnboardedUser
from app.core.errors import NotFound
from app.data.exercises import CATEGORIES
from app.domains.profile.service import get_profile
from app.domains.training import service
from app.domains.training.models import CardioLog, WorkoutSession, WorkoutTemplate
from app.domains.training.plans import SCHEMES
from app.domains.training.schemas import (
    CardioIn,
    CardioOut,
    ExerciseOut,
    GeneratePlanIn,
    PlanDayOut,
    PlanDayUpdate,
    PlanOut,
    SessionIn,
    SessionOut,
    TemplateIn,
    TemplateOut,
)

router = APIRouter(tags=["training"])


@router.get("/exercises", response_model=list[ExerciseOut])
async def exercises(user: OnboardedUser, db: DB, category: str | None = None, q: str | None = None):
    return await service.list_exercises(db, user.id, category, q)


@router.get("/exercises/categories")
async def categories():
    return CATEGORIES


@router.get("/plans/types")
async def plan_types():
    return [{"plan_type": k, "name": s.name, "summary": s.summary} for k, s in SCHEMES.items()]


@router.get("/plans/active", response_model=PlanOut | None)
async def get_active_plan(user: OnboardedUser, db: DB):
    return await service.active_plan(db, user.id)


@router.post("/plans", response_model=PlanOut, status_code=201)
async def generate_plan(body: GeneratePlanIn, user: OnboardedUser, db: DB):
    """Create a plan (or switch plans — the previous one is archived)."""
    return await service.generate_plan(db, await get_profile(db, user.id), body)


@router.put("/plans/days/{day_id}", response_model=PlanDayOut)
async def customize_day(day_id: int, body: PlanDayUpdate, user: OnboardedUser, db: DB):
    return await service.update_plan_day(db, user.id, day_id, body)


@router.get("/templates", response_model=list[TemplateOut])
async def list_templates(user: OnboardedUser, db: DB):
    rows = await db.scalars(select(WorkoutTemplate).where(WorkoutTemplate.user_id == user.id).order_by(WorkoutTemplate.name))
    return [service.template_out(t) for t in rows]


@router.post("/templates", response_model=TemplateOut, status_code=201)
async def create_template(body: TemplateIn, user: OnboardedUser, db: DB):
    return service.template_out(await service.create_template(db, user.id, body))


@router.delete("/templates/{template_id}", status_code=204)
async def delete_template(template_id: int, user: OnboardedUser, db: DB):
    res = await db.execute(delete(WorkoutTemplate).where(WorkoutTemplate.id == template_id, WorkoutTemplate.user_id == user.id))
    if res.rowcount == 0:
        raise NotFound("Template")
    await db.commit()


@router.post("/workouts", response_model=SessionOut, status_code=201)
async def log_workout(body: SessionIn, user: OnboardedUser, db: DB):
    profile = await get_profile(db, user.id)
    return service.session_out(await service.log_session(db, user.id, profile.weight_kg, body))


@router.get("/workouts")
async def list_workouts(
    user: OnboardedUser, db: DB, start: date | None = None, end: date | None = None,
    page: int = Query(1, ge=1), page_size: int = Query(10, ge=1, le=50),
):
    end = end or date.today()
    start = start or end - timedelta(days=365)
    rows, total = await service.list_sessions(db, user.id, start, end, (page - 1) * page_size, page_size)
    return {"items": [service.session_out(s) for s in rows], "total": total, "page": page, "page_size": page_size}


@router.get("/workouts/{session_id}", response_model=SessionOut)
async def get_workout(session_id: int, user: OnboardedUser, db: DB):
    return service.session_out(await service.get_session(db, user.id, session_id))


@router.delete("/workouts/{session_id}", status_code=204)
async def delete_workout(session_id: int, user: OnboardedUser, db: DB):
    res = await db.execute(delete(WorkoutSession).where(WorkoutSession.id == session_id, WorkoutSession.user_id == user.id))
    if res.rowcount == 0:
        raise NotFound("Workout")
    await db.commit()


@router.get("/progress/exercises/{exercise_id}")
async def exercise_progress(exercise_id: int, user: OnboardedUser, db: DB):
    return await service.exercise_progress(db, user.id, exercise_id)


@router.get("/progress/records")
async def records(user: OnboardedUser, db: DB):
    return await service.personal_records(db, user.id)


@router.post("/cardio", response_model=CardioOut, status_code=201)
async def log_cardio(body: CardioIn, user: OnboardedUser, db: DB):
    profile = await get_profile(db, user.id)
    return await service.log_cardio(db, user.id, profile.weight_kg, body)


@router.get("/cardio", response_model=list[CardioOut])
async def list_cardio(user: OnboardedUser, db: DB, start: date | None = None, end: date | None = None, activity: str | None = None):
    end = end or date.today()
    start = start or end - timedelta(days=90)
    stmt = select(CardioLog).where(CardioLog.user_id == user.id, CardioLog.performed_on.between(start, end))
    if activity:
        stmt = stmt.where(CardioLog.activity == activity)
    return list(await db.scalars(stmt.order_by(CardioLog.performed_on.desc(), CardioLog.id.desc())))


@router.delete("/cardio/{cardio_id}", status_code=204)
async def delete_cardio(cardio_id: int, user: OnboardedUser, db: DB):
    res = await db.execute(delete(CardioLog).where(CardioLog.id == cardio_id, CardioLog.user_id == user.id))
    if res.rowcount == 0:
        raise NotFound("Cardio entry")
    await db.commit()
