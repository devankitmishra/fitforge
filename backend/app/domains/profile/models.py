from sqlalchemy import Float, ForeignKey, Integer, String
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.db import Base, TimestampMixin


class Profile(Base, TimestampMixin):
    """Onboarding answers. One row per user. Current weight is mirrored from the latest body metric."""

    __tablename__ = "profiles"

    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)

    # Body
    age: Mapped[int] = mapped_column(Integer)
    sex: Mapped[str | None] = mapped_column(String(10))
    height_cm: Mapped[float] = mapped_column(Float)
    weight_kg: Mapped[float] = mapped_column(Float)
    target_weight_kg: Mapped[float | None] = mapped_column(Float)
    waist_cm: Mapped[float | None] = mapped_column(Float)

    # Lifestyle & training
    activity_level: Mapped[str] = mapped_column(String(20))
    occupation: Mapped[str | None] = mapped_column(String(20))
    experience: Mapped[str] = mapped_column(String(20), default="beginner")
    equipment: Mapped[list[str]] = mapped_column(JSONB, default=list)
    goal: Mapped[str] = mapped_column(String(30))
    workout_days_per_week: Mapped[int] = mapped_column(Integer, default=3)
    session_minutes: Mapped[int] = mapped_column(Integer, default=45)
    workout_time: Mapped[str | None] = mapped_column(String(20))  # morning / afternoon / evening
    wake_time: Mapped[str | None] = mapped_column(String(5))  # "06:30"
    sleep_time: Mapped[str | None] = mapped_column(String(5))

    # Food
    dietary_pattern: Mapped[str] = mapped_column(String(20), default="non_vegetarian")
    allergies: Mapped[list[str]] = mapped_column(JSONB, default=list)
    restrictions: Mapped[list[str]] = mapped_column(JSONB, default=list)
    available_foods: Mapped[list[str]] = mapped_column(JSONB, default=list)  # food slugs
    preferred_foods: Mapped[list[str]] = mapped_column(JSONB, default=list)
    disliked_foods: Mapped[list[str]] = mapped_column(JSONB, default=list)
    budget: Mapped[str | None] = mapped_column(String(10))  # low / medium / high
    cooking_minutes: Mapped[int] = mapped_column(Integer, default=30)
    meals_per_day: Mapped[int] = mapped_column(Integer, default=4)

    user: Mapped["User"] = relationship(back_populates="profile", lazy="raise")  # noqa: F821
