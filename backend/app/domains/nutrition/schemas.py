from datetime import date
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

Meal = Literal["breakfast", "lunch", "dinner", "snack"]


class Macros(BaseModel):
    kcal: float = 0
    protein: float = 0
    carbs: float = 0
    fat: float = 0
    fiber: float = 0


class FoodOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    slug: str
    name: str
    category: str
    source: str
    kcal: float
    protein: float
    carbs: float
    fat: float
    fiber: float
    diet: str
    allergens: list[str]
    units: dict[str, float]


class CustomFoodIn(BaseModel):
    name: str = Field(min_length=2, max_length=160)
    category: str = "other"
    kcal: float = Field(ge=0, le=950)
    protein: float = Field(ge=0, le=100)
    carbs: float = Field(ge=0, le=100)
    fat: float = Field(ge=0, le=100)
    fiber: float = Field(default=0, ge=0, le=100)
    diet: Literal["vegan", "vegetarian", "egg", "fish", "meat"] = "vegan"
    allergens: list[str] = []
    units: dict[str, float] = {}


class LogEntryIn(BaseModel):
    food_id: int
    quantity: float = Field(gt=0, le=5000)
    unit: str = "g"


class LogIn(BaseModel):
    logged_on: date
    meal: Meal
    entries: list[LogEntryIn] = Field(min_length=1, max_length=30)
    is_social_event: bool = False
    note: str | None = Field(default=None, max_length=300)


class EstimatedFoodLogIn(BaseModel):
    logged_on: date
    meal: Meal
    name: str = Field(min_length=2, max_length=160)
    grams: float = Field(gt=0, le=5000, allow_inf_nan=False)
    kcal: float = Field(ge=0, le=50000, allow_inf_nan=False)
    kcal_low: float = Field(ge=0, le=50000, allow_inf_nan=False)
    kcal_high: float = Field(ge=0, le=50000, allow_inf_nan=False)
    protein: float = Field(ge=0, le=5000, allow_inf_nan=False)
    carbs: float = Field(ge=0, le=5000, allow_inf_nan=False)
    fat: float = Field(ge=0, le=5000, allow_inf_nan=False)
    fiber: float = Field(ge=0, le=5000, allow_inf_nan=False)
    is_social_event: bool = False

    @field_validator("name")
    @classmethod
    def strip_name(cls, value: str) -> str:
        value = value.strip()
        if len(value) < 2:
            raise ValueError("Enter a food name")
        return value

    @model_validator(mode="after")
    def validate_estimate(self) -> "EstimatedFoodLogIn":
        if not self.kcal_low <= self.kcal <= self.kcal_high:
            raise ValueError("The estimated calories must be inside the calorie range")
        if self.protein + self.carbs + self.fat > self.grams * 1.05:
            raise ValueError("Estimated macros cannot exceed the food weight")
        return self


class LogUpdate(BaseModel):
    quantity: float | None = Field(default=None, gt=0, le=5000)
    unit: str | None = None
    meal: Meal | None = None


class FoodLogOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    logged_on: date
    meal: str
    food_id: int | None
    name: str
    quantity: float
    unit: str
    grams: float
    kcal: float
    protein: float
    carbs: float
    fat: float
    fiber: float
    kcal_low: float | None
    kcal_high: float | None
    method: str
    is_estimate: bool
    is_social_event: bool
    note: str | None


class MealGroup(BaseModel):
    meal: str
    entries: list[FoodLogOut]
    totals: Macros


class DiaryOut(BaseModel):
    day: date
    meals: list[MealGroup]
    totals: Macros
    targets: Macros
    remaining: Macros
    has_estimates: bool


class RecipeItemIn(BaseModel):
    food_id: int
    quantity: float = Field(gt=0, le=10000)
    unit: str = "g"


class RecipeIn(BaseModel):
    name: str = Field(min_length=2, max_length=160)
    kind: Literal["recipe", "saved_meal"] = "recipe"
    servings: float = Field(default=1, gt=0, le=50)
    instructions: str | None = Field(default=None, max_length=5000)
    items: list[RecipeItemIn] = Field(min_length=1, max_length=40)


class RecipeItemOut(BaseModel):
    food_id: int
    name: str
    quantity: float
    unit: str
    grams: float


class RecipeOut(BaseModel):
    id: int
    name: str
    kind: str
    servings: float
    instructions: str | None
    items: list[RecipeItemOut]
    total: Macros
    per_serving: Macros


class LogRecipeIn(BaseModel):
    logged_on: date
    meal: Meal
    servings: float = Field(default=1, gt=0, le=20)
