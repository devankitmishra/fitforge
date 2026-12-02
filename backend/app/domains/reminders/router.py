"""Reminders are stored server-side; the web app checks /reminders/due every minute while open and
shows a browser notification. Push notifications when the app is closed (Web Push / mobile) are planned."""

from typing import Literal

from fastapi import APIRouter, Query
from pydantic import BaseModel, ConfigDict, Field, field_validator
from sqlalchemy import delete, select

from app.core.deps import DB, OnboardedUser
from app.core.errors import NotFound
from app.domains.profile.service import get_profile
from app.domains.reminders.models import Reminder

router = APIRouter(prefix="/reminders", tags=["reminders"])
Kind = Literal["meal", "water", "workout", "activity", "weight", "weekly_review"]
TIME = r"^([01]\d|2[0-3]):[0-5]\d$"


class ReminderIn(BaseModel):
    kind: Kind
    label: str = Field(min_length=1, max_length=120)
    time: str = Field(pattern=TIME)
    days: list[int] = Field(default_factory=lambda: list(range(7)))
    enabled: bool = True

    @field_validator("days")
    @classmethod
    def _days(cls, v: list[int]) -> list[int]:
        if not v or any(d < 0 or d > 6 for d in v):
            raise ValueError("days must contain values 0 (Mon) to 6 (Sun)")
        return sorted(set(v))


class ReminderOut(ReminderIn):
    model_config = ConfigDict(from_attributes=True)
    id: int


def _shift(hhmm: str, minutes: int) -> str:
    h, m = map(int, hhmm.split(":"))
    total = (h * 60 + m + minutes) % (24 * 60)
    return f"{total // 60:02d}:{total % 60:02d}"


@router.get("", response_model=list[ReminderOut])
async def list_reminders(user: OnboardedUser, db: DB):
    return list(await db.scalars(select(Reminder).where(Reminder.user_id == user.id).order_by(Reminder.time)))


@router.post("", response_model=ReminderOut, status_code=201)
async def create(body: ReminderIn, user: OnboardedUser, db: DB):
    r = Reminder(user_id=user.id, **body.model_dump())
    db.add(r)
    await db.commit()
    await db.refresh(r)
    return r


@router.post("/defaults", response_model=list[ReminderOut], status_code=201)
async def create_defaults(user: OnboardedUser, db: DB):
    """Sensible starting reminders derived from the onboarding schedule (only if the user has none)."""
    if await db.scalar(select(Reminder.id).where(Reminder.user_id == user.id).limit(1)):
        return await list_reminders(user, db)
    p = await get_profile(db, user.id)
    wake = p.wake_time or "07:00"
    workout = {"morning": _shift(wake, 60), "afternoon": "16:00", "evening": "18:30"}.get(p.workout_time or "", "18:00")
    items = [
        ("meal", "Breakfast", _shift(wake, 60)), ("meal", "Lunch", "13:00"), ("meal", "Dinner", "20:00"),
        ("water", "Drink a glass of water", "11:00"), ("water", "Drink a glass of water", "16:00"),
        ("workout", "Workout time", workout), ("weight", "Morning weigh-in", _shift(wake, 10)),
        ("activity", "Go for a 10-minute walk", "17:30"),
    ]
    rows = [Reminder(user_id=user.id, kind=k, label=label, time=t) for k, label, t in items]
    rows.append(Reminder(user_id=user.id, kind="weekly_review", label="Review your weekly progress", time="10:00", days=[6]))
    db.add_all(rows)
    await db.commit()
    return await list_reminders(user, db)


@router.put("/{reminder_id}", response_model=ReminderOut)
async def update(reminder_id: int, body: ReminderIn, user: OnboardedUser, db: DB):
    r = await db.scalar(select(Reminder).where(Reminder.id == reminder_id, Reminder.user_id == user.id))
    if r is None:
        raise NotFound("Reminder")
    for k, v in body.model_dump().items():
        setattr(r, k, v)
    await db.commit()
    await db.refresh(r)
    return r


@router.delete("/{reminder_id}", status_code=204)
async def remove(reminder_id: int, user: OnboardedUser, db: DB):
    res = await db.execute(delete(Reminder).where(Reminder.id == reminder_id, Reminder.user_id == user.id))
    if res.rowcount == 0:
        raise NotFound("Reminder")
    await db.commit()


@router.get("/due", response_model=list[ReminderOut])
async def due(user: OnboardedUser, db: DB, weekday: int = Query(ge=0, le=6), time: str = Query(pattern=TIME)):
    """The client passes its LOCAL weekday and HH:MM so time zones are handled by the browser."""
    rows = await db.scalars(select(Reminder).where(Reminder.user_id == user.id, Reminder.enabled.is_(True), Reminder.time == time))
    return [r for r in rows if weekday in r.days]
