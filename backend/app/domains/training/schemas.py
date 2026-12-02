from datetime import date
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.domains.training.plans import PLAN_TYPES

PlanType = Literal[tuple(PLAN_TYPES)]  # type: ignore[valid-type]


class ExerciseOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    slug: str
    name: str
    category: str
    pattern: str
    equipment: list[str]
    level: int
    muscles: list[str]
    steps: list[str]
    tip: str
    mistake: str


class PlanExercise(BaseModel):
    exercise_id: int
    slug: str = ""
    name: str = ""
    sets: int = Field(ge=1, le=10)
    reps: str = Field(min_length=1, max_length=30)
    rest_s: int = Field(ge=0, le=600)
    notes: str = Field(default="", max_length=200)


class PlanDayOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    weekday: int
    title: str
    focus: str
    est_minutes: int
    exercises: list[PlanExercise]
    cardio: str | None


class PlanOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    plan_type: str
    name: str
    status: str
    summary: str
    progression: list[str]
    cardio: list[str]
    params: dict
    days: list[PlanDayOut]


class GeneratePlanIn(BaseModel):
    plan_type: PlanType | None = None  # default: recommended from profile
    days_per_week: int | None = Field(default=None, ge=1, le=6)
    session_minutes: int | None = Field(default=None, ge=20, le=150)


class PlanDayUpdate(BaseModel):
    title: str | None = Field(default=None, max_length=60)
    exercises: list[PlanExercise]


class TemplateItemIn(BaseModel):
    exercise_id: int
    sets: int = Field(default=3, ge=1, le=10)
    reps: str = Field(default="8-12", max_length=20)
    rest_s: int = Field(default=90, ge=0, le=600)


class TemplateIn(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    items: list[TemplateItemIn] = Field(min_length=1, max_length=20)


class TemplateItemOut(TemplateItemIn):
    exercise_name: str


class TemplateOut(BaseModel):
    id: int
    name: str
    items: list[TemplateItemOut]


class SetIn(BaseModel):
    exercise_id: int
    set_number: int = Field(ge=1, le=20)
    weight_kg: float = Field(default=0, ge=0, le=500)
    reps: int = Field(ge=0, le=200)
    rest_s: int | None = Field(default=None, ge=0, le=900)
    rpe: float | None = Field(default=None, ge=1, le=10)


class SessionIn(BaseModel):
    performed_on: date
    name: str = Field(min_length=1, max_length=120)
    plan_day_id: int | None = None
    duration_min: int = Field(ge=1, le=300)
    intensity: Literal["light", "moderate", "vigorous"] = "moderate"
    notes: str | None = Field(default=None, max_length=500)
    sets: list[SetIn] = Field(min_length=1, max_length=150)


class SetOut(SetIn):
    model_config = ConfigDict(from_attributes=True)
    id: int
    exercise_name: str
    category: str


class SessionOut(BaseModel):
    id: int
    performed_on: date
    name: str
    plan_day_id: int | None
    duration_min: int
    kcal_estimated: float
    notes: str | None
    total_volume_kg: float
    sets: list[SetOut]


class CardioIn(BaseModel):
    performed_on: date
    activity: Literal["walking", "running", "cycling", "skipping", "treadmill", "other"]
    intensity: Literal["light", "moderate", "vigorous"] = "moderate"
    duration_min: float = Field(gt=0, le=600)
    distance_km: float | None = Field(default=None, gt=0, le=300)
    steps: int | None = Field(default=None, ge=0, le=100_000)
    reps: int | None = Field(default=None, ge=0, le=20_000)
    notes: str | None = Field(default=None, max_length=300)


class CardioOut(CardioIn):
    model_config = ConfigDict(from_attributes=True)
    id: int
    avg_speed_kmh: float | None
    pace_min_per_km: float | None
    met: float
    kcal_estimated: float
