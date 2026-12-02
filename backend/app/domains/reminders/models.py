from sqlalchemy import Boolean, ForeignKey, String
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base, TimestampMixin


class Reminder(Base, TimestampMixin):
    __tablename__ = "reminders"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    kind: Mapped[str] = mapped_column(String(20))  # meal | water | workout | activity | weight | weekly_review
    label: Mapped[str] = mapped_column(String(120))
    time: Mapped[str] = mapped_column(String(5))  # "HH:MM", user's local time
    days: Mapped[list[int]] = mapped_column(JSONB, default=lambda: [0, 1, 2, 3, 4, 5, 6])  # 0 = Monday
    enabled: Mapped[bool] = mapped_column(Boolean, default=True)
