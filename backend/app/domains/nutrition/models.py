from datetime import date

from sqlalchemy import Boolean, Date, Float, ForeignKey, Index, Integer, String, Text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.db import Base, TimestampMixin


class Food(Base, TimestampMixin):
    """Nutrition per 100 g. owner_user_id NULL = shared catalogue; set = a user's private custom food."""

    __tablename__ = "foods"
    __table_args__ = (Index("ix_foods_name_trgm", "name", postgresql_using="gin", postgresql_ops={"name": "gin_trgm_ops"}),)

    id: Mapped[int] = mapped_column(primary_key=True)
    slug: Mapped[str] = mapped_column(String(80), unique=True)
    name: Mapped[str] = mapped_column(String(160))
    category: Mapped[str] = mapped_column(String(30), default="other")
    source: Mapped[str] = mapped_column(String(20), default="curated")  # curated | openfoodfacts | user
    barcode: Mapped[str | None] = mapped_column(String(32), unique=True)
    owner_user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    kcal: Mapped[float] = mapped_column(Float)
    protein: Mapped[float] = mapped_column(Float)
    carbs: Mapped[float] = mapped_column(Float)
    fat: Mapped[float] = mapped_column(Float)
    fiber: Mapped[float] = mapped_column(Float, default=0)
    diet: Mapped[str] = mapped_column(String(20), default="vegan")
    allergens: Mapped[list[str]] = mapped_column(JSONB, default=list)
    units: Mapped[dict[str, float]] = mapped_column(JSONB, default=dict)


class FoodLog(Base, TimestampMixin):
    """A diary entry. Nutrients are snapshotted at log time so later food edits never rewrite history."""

    __tablename__ = "food_logs"
    __table_args__ = (Index("ix_food_logs_user_day", "user_id", "logged_on"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    logged_on: Mapped[date] = mapped_column(Date)
    meal: Mapped[str] = mapped_column(String(12))  # breakfast | lunch | dinner | snack
    food_id: Mapped[int | None] = mapped_column(ForeignKey("foods.id", ondelete="SET NULL"))
    name: Mapped[str] = mapped_column(String(160))
    quantity: Mapped[float] = mapped_column(Float)
    unit: Mapped[str] = mapped_column(String(20))
    grams: Mapped[float] = mapped_column(Float)
    kcal: Mapped[float] = mapped_column(Float)
    protein: Mapped[float] = mapped_column(Float)
    carbs: Mapped[float] = mapped_column(Float)
    fat: Mapped[float] = mapped_column(Float)
    fiber: Mapped[float] = mapped_column(Float, default=0)
    kcal_low: Mapped[float | None] = mapped_column(Float)  # set for image estimates
    kcal_high: Mapped[float | None] = mapped_column(Float)
    method: Mapped[str] = mapped_column(String(20), default="manual")  # manual | image | combined | recipe | plan
    is_estimate: Mapped[bool] = mapped_column(Boolean, default=False)
    is_social_event: Mapped[bool] = mapped_column(Boolean, default=False)
    note: Mapped[str | None] = mapped_column(String(300))


class Recipe(Base, TimestampMixin):
    """A user's custom recipe or saved meal (kind='saved_meal', servings=1)."""

    __tablename__ = "recipes"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    kind: Mapped[str] = mapped_column(String(12), default="recipe")  # recipe | saved_meal
    name: Mapped[str] = mapped_column(String(160))
    servings: Mapped[float] = mapped_column(Float, default=1)
    instructions: Mapped[str | None] = mapped_column(Text)

    items: Mapped[list["RecipeItem"]] = relationship(
        back_populates="recipe", cascade="all, delete-orphan", lazy="selectin", order_by="RecipeItem.id"
    )


class RecipeItem(Base):
    __tablename__ = "recipe_items"

    id: Mapped[int] = mapped_column(primary_key=True)
    recipe_id: Mapped[int] = mapped_column(ForeignKey("recipes.id", ondelete="CASCADE"), index=True)
    food_id: Mapped[int] = mapped_column(ForeignKey("foods.id", ondelete="RESTRICT"))
    quantity: Mapped[float] = mapped_column(Float)
    unit: Mapped[str] = mapped_column(String(20))
    grams: Mapped[float] = mapped_column(Float)

    recipe: Mapped[Recipe] = relationship(back_populates="items")
    food: Mapped[Food] = relationship(lazy="selectin")


class MealPlan(Base, TimestampMixin):
    __tablename__ = "meal_plans"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    kind: Mapped[str] = mapped_column(String(10))  # daily | weekly
    start_date: Mapped[date] = mapped_column(Date)
    days: Mapped[int] = mapped_column(Integer)
    status: Mapped[str] = mapped_column(String(12), default="active")  # active | archived
    source: Mapped[str] = mapped_column(String(10))  # ai | rules
    targets: Mapped[dict] = mapped_column(JSONB)
    notes: Mapped[str | None] = mapped_column(Text)

    meals: Mapped[list["MealPlanMeal"]] = relationship(
        back_populates="plan", cascade="all, delete-orphan", lazy="selectin",
        order_by="(MealPlanMeal.day_index, MealPlanMeal.position)",
    )


class MealPlanMeal(Base):
    """items: [{food_id, slug, name, grams, quantity, unit, kcal, protein, carbs, fat, fiber}] — computed by code."""

    __tablename__ = "meal_plan_meals"

    id: Mapped[int] = mapped_column(primary_key=True)
    plan_id: Mapped[int] = mapped_column(ForeignKey("meal_plans.id", ondelete="CASCADE"), index=True)
    day_index: Mapped[int] = mapped_column(Integer)
    position: Mapped[int] = mapped_column(Integer)
    slot: Mapped[str] = mapped_column(String(12))
    name: Mapped[str] = mapped_column(String(160))
    items: Mapped[list[dict]] = mapped_column(JSONB)
    kcal: Mapped[float] = mapped_column(Float)
    protein: Mapped[float] = mapped_column(Float)
    carbs: Mapped[float] = mapped_column(Float)
    fat: Mapped[float] = mapped_column(Float)
    fiber: Mapped[float] = mapped_column(Float)

    plan: Mapped[MealPlan] = relationship(back_populates="meals")
