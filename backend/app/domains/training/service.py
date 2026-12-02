from collections import defaultdict
from datetime import date

from sqlalchemy import func, or_, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import AppError, NotFound
from app.data.exercises import EXERCISES
from app.domains.profile.models import Profile
from app.domains.profile.service import recommended_plan_type
from app.domains.training import calc
from app.domains.training.models import (
    CardioLog,
    Exercise,
    PlanDay,
    SetLog,
    TemplateExercise,
    WorkoutPlan,
    WorkoutSession,
    WorkoutTemplate,
)
from app.domains.training.plans import build_plan
from app.domains.training.schemas import (
    CardioIn,
    GeneratePlanIn,
    PlanDayUpdate,
    SessionIn,
    TemplateIn,
)


async def seed_exercises(db: AsyncSession) -> int:
    existing = set(await db.scalars(select(Exercise.slug)))
    new = [Exercise(**e) for e in EXERCISES if e["slug"] not in existing]
    db.add_all(new)
    await db.commit()
    return len(new)


def _visible(user_id: int):
    return or_(Exercise.owner_user_id.is_(None), Exercise.owner_user_id == user_id)


async def list_exercises(db: AsyncSession, user_id: int, category: str | None = None, q: str | None = None) -> list[Exercise]:
    stmt = select(Exercise).where(_visible(user_id)).order_by(Exercise.category, Exercise.level, Exercise.name)
    if category:
        stmt = stmt.where(Exercise.category == category)
    if q:
        stmt = stmt.where(Exercise.name.ilike(f"%{q}%"))
    return list(await db.scalars(stmt))


async def get_exercises_by_ids(db: AsyncSession, user_id: int, ids: set[int]) -> dict[int, Exercise]:
    rows = await db.scalars(select(Exercise).where(Exercise.id.in_(ids), _visible(user_id)))
    found = {e.id: e for e in rows}
    missing = ids - found.keys()
    if missing:
        raise AppError(f"Unknown exercise id(s): {sorted(missing)}", "unknown_exercise", 422)
    return found


# ---------- plans ----------

async def active_plan(db: AsyncSession, user_id: int) -> WorkoutPlan | None:
    return await db.scalar(select(WorkoutPlan).where(WorkoutPlan.user_id == user_id, WorkoutPlan.status == "active"))


async def generate_plan(db: AsyncSession, profile: Profile, data: GeneratePlanIn) -> WorkoutPlan:
    catalogue = [
        {"id": e.id, "slug": e.slug, "name": e.name, "pattern": e.pattern, "equipment": e.equipment, "level": e.level}
        for e in await db.scalars(select(Exercise).where(Exercise.owner_user_id.is_(None)))
    ]
    spec = build_plan(
        plan_type=data.plan_type or recommended_plan_type(profile),
        experience=profile.experience,
        equipment=profile.equipment,
        days_per_week=data.days_per_week or profile.workout_days_per_week,
        session_minutes=data.session_minutes or profile.session_minutes,
        exercises=catalogue,
    )
    # Switching plans archives the old one (history is kept).
    await db.execute(
        update(WorkoutPlan).where(WorkoutPlan.user_id == profile.user_id, WorkoutPlan.status == "active").values(status="archived")
    )
    plan = WorkoutPlan(
        user_id=profile.user_id, plan_type=spec["plan_type"], name=spec["name"], summary=spec["summary"],
        progression=spec["progression"], cardio=spec["cardio"], params=spec["params"],
        days=[PlanDay(**d) for d in spec["days"]],
    )
    db.add(plan)
    await db.commit()
    return await db.scalar(select(WorkoutPlan).where(WorkoutPlan.id == plan.id))


async def update_plan_day(db: AsyncSession, user_id: int, day_id: int, data: PlanDayUpdate) -> PlanDay:
    day = await db.scalar(
        select(PlanDay).join(WorkoutPlan).where(PlanDay.id == day_id, WorkoutPlan.user_id == user_id)
    )
    if day is None:
        raise NotFound("Plan day")
    exercises = await get_exercises_by_ids(db, user_id, {e.exercise_id for e in data.exercises}) if data.exercises else {}
    items = []
    for e in data.exercises:
        ex = exercises[e.exercise_id]
        items.append({**e.model_dump(), "slug": ex.slug, "name": ex.name})
    day.exercises = items
    if data.title:
        day.title = data.title
    if items and day.focus in ("rest", "cardio"):
        day.focus = "custom"
    day.est_minutes = round(10 + sum(i["sets"] * (40 + i["rest_s"]) / 60 + 1.5 for i in items)) if items else day.est_minutes
    await db.commit()
    await db.refresh(day)
    return day


# ---------- templates ----------

async def create_template(db: AsyncSession, user_id: int, data: TemplateIn) -> WorkoutTemplate:
    await get_exercises_by_ids(db, user_id, {i.exercise_id for i in data.items})
    tpl = WorkoutTemplate(user_id=user_id, name=data.name)
    for pos, it in enumerate(data.items):
        tpl.items.append(TemplateExercise(position=pos, **it.model_dump()))
    db.add(tpl)
    await db.commit()
    return await db.scalar(select(WorkoutTemplate).where(WorkoutTemplate.id == tpl.id))


def template_out(t: WorkoutTemplate) -> dict:
    return {
        "id": t.id, "name": t.name,
        "items": [{"exercise_id": i.exercise_id, "exercise_name": i.exercise.name, "sets": i.sets, "reps": i.reps, "rest_s": i.rest_s} for i in t.items],
    }


# ---------- sessions ----------

async def log_session(db: AsyncSession, user_id: int, weight_kg: float, data: SessionIn) -> WorkoutSession:
    await get_exercises_by_ids(db, user_id, {s.exercise_id for s in data.sets})
    if data.plan_day_id:
        owned = await db.scalar(select(PlanDay.id).join(WorkoutPlan).where(PlanDay.id == data.plan_day_id, WorkoutPlan.user_id == user_id))
        if not owned:
            raise NotFound("Plan day")
    session = WorkoutSession(
        user_id=user_id, performed_on=data.performed_on, name=data.name, plan_day_id=data.plan_day_id,
        duration_min=data.duration_min, notes=data.notes,
        kcal_estimated=calc.kcal_from_met(calc.STRENGTH_MET[data.intensity], weight_kg, data.duration_min),
        sets=[SetLog(**s.model_dump()) for s in data.sets],
    )
    db.add(session)
    await db.commit()
    return await get_session(db, user_id, session.id)


async def get_session(db: AsyncSession, user_id: int, session_id: int) -> WorkoutSession:
    s = await db.scalar(select(WorkoutSession).where(WorkoutSession.id == session_id, WorkoutSession.user_id == user_id))
    if s is None:
        raise NotFound("Workout")
    return s


def session_out(s: WorkoutSession) -> dict:
    return {
        "id": s.id, "performed_on": s.performed_on, "name": s.name, "plan_day_id": s.plan_day_id,
        "duration_min": s.duration_min, "kcal_estimated": s.kcal_estimated, "notes": s.notes,
        "total_volume_kg": round(sum(calc.set_volume(x.weight_kg, x.reps) for x in s.sets), 1),
        "sets": [
            {"id": x.id, "exercise_id": x.exercise_id, "exercise_name": x.exercise.name, "category": x.exercise.category,
             "set_number": x.set_number, "weight_kg": x.weight_kg, "reps": x.reps, "rest_s": x.rest_s, "rpe": x.rpe}
            for x in s.sets
        ],
    }


async def list_sessions(db: AsyncSession, user_id: int, start: date, end: date, offset: int, limit: int) -> tuple[list[WorkoutSession], int]:
    base = select(WorkoutSession).where(WorkoutSession.user_id == user_id, WorkoutSession.performed_on.between(start, end))
    total = await db.scalar(select(func.count()).select_from(base.subquery()))
    rows = await db.scalars(base.order_by(WorkoutSession.performed_on.desc(), WorkoutSession.id.desc()).offset(offset).limit(limit))
    return list(rows), total or 0


async def exercise_progress(db: AsyncSession, user_id: int, exercise_id: int) -> dict:
    ex = (await get_exercises_by_ids(db, user_id, {exercise_id}))[exercise_id]
    rows = (
        await db.execute(
            select(WorkoutSession.performed_on, SetLog.weight_kg, SetLog.reps)
            .join(SetLog, SetLog.session_id == WorkoutSession.id)
            .where(WorkoutSession.user_id == user_id, SetLog.exercise_id == exercise_id)
            .order_by(WorkoutSession.performed_on)
        )
    ).all()
    by_day: dict[date, dict] = defaultdict(lambda: {"best_weight": 0.0, "best_reps": 0, "e1rm": 0.0, "volume": 0.0, "sets": 0})
    for day, w, r in rows:
        d = by_day[day]
        d["sets"] += 1
        d["volume"] += calc.set_volume(w, r)
        if (w, r) > (d["best_weight"], d["best_reps"]):
            d["best_weight"], d["best_reps"] = w, r
        d["e1rm"] = max(d["e1rm"], calc.epley_1rm(w, r))
    history = [{"day": k, **{kk: round(vv, 1) if isinstance(vv, float) else vv for kk, vv in v.items()}} for k, v in sorted(by_day.items())]
    prs = {
        "max_weight": max((h["best_weight"] for h in history), default=0),
        "best_e1rm": max((h["e1rm"] for h in history), default=0),
        "max_session_volume": max((h["volume"] for h in history), default=0),
        "max_reps": max((r for _, _, r in rows), default=0),
    }
    return {"exercise_id": ex.id, "exercise_name": ex.name, "is_bodyweight": "none" in ex.equipment, "history": history, "personal_records": prs}


async def personal_records(db: AsyncSession, user_id: int) -> list[dict]:
    rows = (
        await db.execute(
            select(SetLog.exercise_id, Exercise.name, func.max(SetLog.weight_kg), func.max(SetLog.reps), func.count(SetLog.id))
            .join(WorkoutSession, SetLog.session_id == WorkoutSession.id)
            .join(Exercise, Exercise.id == SetLog.exercise_id)
            .where(WorkoutSession.user_id == user_id)
            .group_by(SetLog.exercise_id, Exercise.name)
            .order_by(func.count(SetLog.id).desc())
        )
    ).all()
    return [{"exercise_id": r[0], "exercise_name": r[1], "max_weight_kg": r[2], "max_reps": r[3], "total_sets": r[4]} for r in rows]


# ---------- cardio ----------

async def log_cardio(db: AsyncSession, user_id: int, weight_kg: float, data: CardioIn) -> CardioLog:
    derived = calc.cardio_derived(data.activity, data.intensity, data.duration_min, data.distance_km, weight_kg)
    entry = CardioLog(user_id=user_id, **data.model_dump(), **derived)
    db.add(entry)
    await db.commit()
    await db.refresh(entry)
    return entry
