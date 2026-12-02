from datetime import date, timedelta

from fastapi import APIRouter, Query
from pydantic import BaseModel, ConfigDict, Field, model_validator
from sqlalchemy import delete, select
from sqlalchemy.dialects.postgresql import insert

from app.core.deps import DB, OnboardedUser
from app.core.errors import NotFound
from app.domains.metrics.models import BodyMetric, DailyActivity, WaterLog
from app.domains.profile.service import sync_current_weight

router = APIRouter(prefix="/metrics", tags=["metrics"])


class BodyMetricIn(BaseModel):
    measured_on: date
    weight_kg: float | None = Field(default=None, ge=30, le=300)
    waist_cm: float | None = Field(default=None, ge=40, le=200)
    chest_cm: float | None = Field(default=None, ge=50, le=200)
    hips_cm: float | None = Field(default=None, ge=50, le=200)
    arm_cm: float | None = Field(default=None, ge=15, le=80)
    thigh_cm: float | None = Field(default=None, ge=25, le=110)

    @model_validator(mode="after")
    def _something(self):
        if all(getattr(self, f) is None for f in ("weight_kg", "waist_cm", "chest_cm", "hips_cm", "arm_cm", "thigh_cm")):
            raise ValueError("Enter at least one measurement")
        if self.measured_on > date.today():
            raise ValueError("Measurement date cannot be in the future")
        return self


class BodyMetricOut(BodyMetricIn):
    model_config = ConfigDict(from_attributes=True)
    id: int

    @model_validator(mode="after")
    def _something(self):  # no validation on output
        return self


class WaterIn(BaseModel):
    day: date
    add_ml: int = Field(ge=-2000, le=3000)


class StepsIn(BaseModel):
    day: date
    steps: int = Field(ge=0, le=100_000)


@router.post("/body", response_model=BodyMetricOut, status_code=201)
async def upsert_body_metric(body: BodyMetricIn, user: OnboardedUser, db: DB):
    values = body.model_dump()
    stmt = insert(BodyMetric).values(user_id=user.id, **values)
    changed = {k: stmt.excluded[k] for k, v in values.items() if v is not None and k != "measured_on"}
    stmt = stmt.on_conflict_do_update(constraint="uq_body_metrics_user_day", set_=changed).returning(BodyMetric)
    row = (await db.execute(stmt)).scalar_one()
    await db.commit()
    await sync_current_weight(db, user.id)
    return row


@router.get("/body", response_model=list[BodyMetricOut])
async def list_body_metrics(
    user: OnboardedUser, db: DB, start: date | None = None, end: date | None = None, limit: int = Query(365, le=1000)
):
    end = end or date.today()
    start = start or end - timedelta(days=90)
    stmt = (
        select(BodyMetric)
        .where(BodyMetric.user_id == user.id, BodyMetric.measured_on.between(start, end))
        .order_by(BodyMetric.measured_on)
        .limit(limit)
    )
    return list(await db.scalars(stmt))


@router.delete("/body/{metric_id}", status_code=204)
async def delete_body_metric(metric_id: int, user: OnboardedUser, db: DB):
    res = await db.execute(delete(BodyMetric).where(BodyMetric.id == metric_id, BodyMetric.user_id == user.id))
    if res.rowcount == 0:
        raise NotFound("Measurement")
    await db.commit()
    await sync_current_weight(db, user.id)


@router.post("/water")
async def add_water(body: WaterIn, user: OnboardedUser, db: DB):
    stmt = insert(WaterLog).values(user_id=user.id, logged_on=body.day, ml=max(body.add_ml, 0))
    stmt = stmt.on_conflict_do_update(
        constraint="uq_water_logs_user_day", set_={"ml": WaterLog.ml + body.add_ml}
    ).returning(WaterLog.ml)
    ml = (await db.execute(stmt)).scalar_one()
    if ml < 0:
        await db.execute(WaterLog.__table__.update().where(WaterLog.user_id == user.id, WaterLog.logged_on == body.day).values(ml=0))
        ml = 0
    await db.commit()
    return {"day": body.day, "ml": ml}


@router.get("/water/{day}")
async def get_water(day: date, user: OnboardedUser, db: DB):
    ml = await db.scalar(select(WaterLog.ml).where(WaterLog.user_id == user.id, WaterLog.logged_on == day))
    return {"day": day, "ml": ml or 0}


@router.put("/steps")
async def set_steps(body: StepsIn, user: OnboardedUser, db: DB):
    """Manual step entry. Browsers cannot read the phone's step counter; Health Connect/HealthKit sync is planned."""
    stmt = insert(DailyActivity).values(user_id=user.id, day=body.day, steps=body.steps, source="manual")
    stmt = stmt.on_conflict_do_update(constraint="uq_daily_activity_user_day", set_={"steps": body.steps, "source": "manual"})
    await db.execute(stmt)
    await db.commit()
    return {"day": body.day, "steps": body.steps, "source": "manual"}


@router.get("/steps")
async def list_steps(user: OnboardedUser, db: DB, start: date, end: date):
    stmt = select(DailyActivity).where(DailyActivity.user_id == user.id, DailyActivity.day.between(start, end)).order_by(DailyActivity.day)
    return [{"day": a.day, "steps": a.steps, "source": a.source} for a in await db.scalars(stmt)]
