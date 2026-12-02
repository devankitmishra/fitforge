from datetime import date

from sqlalchemy import Date, Float, ForeignKey, Index, Integer, String, Text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.db import Base, TimestampMixin


class Exercise(Base):
    __tablename__ = "exercises"

    id: Mapped[int] = mapped_column(primary_key=True)
    slug: Mapped[str] = mapped_column(String(60), unique=True)
    name: Mapped[str] = mapped_column(String(120))
    category: Mapped[str] = mapped_column(String(20), index=True)
    pattern: Mapped[str] = mapped_column(String(30))
    equipment: Mapped[list[str]] = mapped_column(JSONB)
    level: Mapped[int] = mapped_column(Integer)
    muscles: Mapped[list[str]] = mapped_column(JSONB)
    steps: Mapped[list[str]] = mapped_column(JSONB)
    tip: Mapped[str] = mapped_column(Text)
    mistake: Mapped[str] = mapped_column(Text)
    owner_user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))


class WorkoutPlan(Base, TimestampMixin):
    __tablename__ = "workout_plans"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    plan_type: Mapped[str] = mapped_column(String(40))
    name: Mapped[str] = mapped_column(String(120))
    status: Mapped[str] = mapped_column(String(12), default="active")  # active | archived
    summary: Mapped[str] = mapped_column(Text)
    progression: Mapped[list[str]] = mapped_column(JSONB)
    cardio: Mapped[list[str]] = mapped_column(JSONB)
    params: Mapped[dict] = mapped_column(JSONB)

    days: Mapped[list["PlanDay"]] = relationship(
        back_populates="plan", cascade="all, delete-orphan", lazy="selectin", order_by="PlanDay.weekday"
    )


class PlanDay(Base):
    """exercises: [{exercise_id, slug, name, sets, reps, rest_s, notes}] — editable by the user."""

    __tablename__ = "plan_days"

    id: Mapped[int] = mapped_column(primary_key=True)
    plan_id: Mapped[int] = mapped_column(ForeignKey("workout_plans.id", ondelete="CASCADE"), index=True)
    weekday: Mapped[int] = mapped_column(Integer)  # 0 = Monday
    title: Mapped[str] = mapped_column(String(60))
    focus: Mapped[str] = mapped_column(String(30))  # full_body | upper | lower | push | pull | legs | cardio | rest
    est_minutes: Mapped[int] = mapped_column(Integer, default=0)
    exercises: Mapped[list[dict]] = mapped_column(JSONB, default=list)
    cardio: Mapped[str | None] = mapped_column(String(200))

    plan: Mapped[WorkoutPlan] = relationship(back_populates="days")


class WorkoutTemplate(Base, TimestampMixin):
    __tablename__ = "workout_templates"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    name: Mapped[str] = mapped_column(String(120))
    items: Mapped[list["TemplateExercise"]] = relationship(
        back_populates="template", cascade="all, delete-orphan", lazy="selectin", order_by="TemplateExercise.position"
    )


class TemplateExercise(Base):
    __tablename__ = "template_exercises"

    id: Mapped[int] = mapped_column(primary_key=True)
    template_id: Mapped[int] = mapped_column(ForeignKey("workout_templates.id", ondelete="CASCADE"), index=True)
    exercise_id: Mapped[int] = mapped_column(ForeignKey("exercises.id", ondelete="CASCADE"))
    position: Mapped[int] = mapped_column(Integer)
    sets: Mapped[int] = mapped_column(Integer, default=3)
    reps: Mapped[str] = mapped_column(String(20), default="8-12")
    rest_s: Mapped[int] = mapped_column(Integer, default=90)

    template: Mapped[WorkoutTemplate] = relationship(back_populates="items")
    exercise: Mapped[Exercise] = relationship(lazy="selectin")


class WorkoutSession(Base, TimestampMixin):
    __tablename__ = "workout_sessions"
    __table_args__ = (Index("ix_workout_sessions_user_day", "user_id", "performed_on"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    performed_on: Mapped[date] = mapped_column(Date)
    name: Mapped[str] = mapped_column(String(120))
    plan_day_id: Mapped[int | None] = mapped_column(ForeignKey("plan_days.id", ondelete="SET NULL"))
    duration_min: Mapped[int] = mapped_column(Integer)
    kcal_estimated: Mapped[float] = mapped_column(Float, default=0)
    notes: Mapped[str | None] = mapped_column(String(500))

    sets: Mapped[list["SetLog"]] = relationship(
        back_populates="session", cascade="all, delete-orphan", lazy="selectin", order_by="(SetLog.exercise_id, SetLog.set_number)"
    )


class SetLog(Base):
    __tablename__ = "set_logs"

    id: Mapped[int] = mapped_column(primary_key=True)
    session_id: Mapped[int] = mapped_column(ForeignKey("workout_sessions.id", ondelete="CASCADE"), index=True)
    exercise_id: Mapped[int] = mapped_column(ForeignKey("exercises.id", ondelete="RESTRICT"), index=True)
    set_number: Mapped[int] = mapped_column(Integer)
    weight_kg: Mapped[float] = mapped_column(Float, default=0)
    reps: Mapped[int] = mapped_column(Integer)
    rest_s: Mapped[int | None] = mapped_column(Integer)
    rpe: Mapped[float | None] = mapped_column(Float)

    session: Mapped[WorkoutSession] = relationship(back_populates="sets")
    exercise: Mapped[Exercise] = relationship(lazy="selectin")


class CardioLog(Base, TimestampMixin):
    __tablename__ = "cardio_logs"
    __table_args__ = (Index("ix_cardio_logs_user_day", "user_id", "performed_on"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    performed_on: Mapped[date] = mapped_column(Date)
    activity: Mapped[str] = mapped_column(String(20))  # walking | running | cycling | skipping | treadmill | other
    intensity: Mapped[str] = mapped_column(String(10), default="moderate")
    duration_min: Mapped[float] = mapped_column(Float)
    distance_km: Mapped[float | None] = mapped_column(Float)
    steps: Mapped[int | None] = mapped_column(Integer)
    reps: Mapped[int | None] = mapped_column(Integer)
    avg_speed_kmh: Mapped[float | None] = mapped_column(Float)
    pace_min_per_km: Mapped[float | None] = mapped_column(Float)
    met: Mapped[float] = mapped_column(Float)
    kcal_estimated: Mapped[float] = mapped_column(Float)
    notes: Mapped[str | None] = mapped_column(String(300))
