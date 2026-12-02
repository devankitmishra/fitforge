from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.domains.profile.calculations import ActivityLevel, Goal, Occupation, Sex

Experience = Literal["beginner", "intermediate", "advanced"]
DietaryPattern = Literal["vegan", "vegetarian", "eggetarian", "pescatarian", "non_vegetarian"]
EQUIPMENT = {
    "none", "dumbbells", "barbell", "bench", "machines", "cables", "pullup_bar",
    "resistance_bands", "kettlebell", "treadmill", "stationary_bike", "skipping_rope", "full_gym",
}
TIME_RE = r"^([01]\d|2[0-3]):[0-5]\d$"


def _clean_list(values: list[str]) -> list[str]:
    seen: dict[str, None] = {}
    for v in values:
        v = v.strip().lower()
        if v:
            seen[v] = None
    return list(seen)[:100]


class OnboardingIn(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    age: int = Field(ge=16, le=90, description="This app is for adults and older teens (16+).")
    sex: Sex | None = None
    height_cm: float = Field(ge=120, le=230)
    weight_kg: float = Field(ge=30, le=300)
    target_weight_kg: float | None = Field(default=None, ge=30, le=300)
    waist_cm: float | None = Field(default=None, ge=40, le=200)

    activity_level: ActivityLevel
    occupation: Occupation | None = None
    experience: Experience = "beginner"
    equipment: list[str] = Field(default_factory=list)
    goal: Goal
    workout_days_per_week: int = Field(default=3, ge=1, le=7)
    session_minutes: int = Field(default=45, ge=15, le=150)
    workout_time: Literal["morning", "afternoon", "evening", "flexible"] | None = None
    wake_time: str | None = Field(default=None, pattern=TIME_RE)
    sleep_time: str | None = Field(default=None, pattern=TIME_RE)

    dietary_pattern: DietaryPattern = "non_vegetarian"
    allergies: list[str] = Field(default_factory=list)
    restrictions: list[str] = Field(default_factory=list)
    available_foods: list[str] = Field(default_factory=list)
    preferred_foods: list[str] = Field(default_factory=list)
    disliked_foods: list[str] = Field(default_factory=list)
    budget: Literal["low", "medium", "high"] | None = None
    cooking_minutes: int = Field(default=30, ge=0, le=180)
    meals_per_day: int = Field(default=4, ge=2, le=6)

    @field_validator("allergies", "restrictions", "available_foods", "preferred_foods", "disliked_foods")
    @classmethod
    def _lists(cls, v: list[str]) -> list[str]:
        return _clean_list(v)

    @field_validator("equipment")
    @classmethod
    def _equipment(cls, v: list[str]) -> list[str]:
        v = _clean_list(v)
        unknown = set(v) - EQUIPMENT
        if unknown:
            raise ValueError(f"Unknown equipment: {', '.join(sorted(unknown))}")
        return v or ["none"]

    @model_validator(mode="after")
    def _waist_plausible(self):
        if self.waist_cm and self.waist_cm > self.height_cm:
            raise ValueError("Waist cannot be larger than height")
        return self


class ProfileUpdate(BaseModel):
    """PATCH: every field optional. Same validation as onboarding."""

    target_weight_kg: float | None = Field(default=None, ge=30, le=300)
    waist_cm: float | None = Field(default=None, ge=40, le=200)
    activity_level: ActivityLevel | None = None
    occupation: Occupation | None = None
    experience: Experience | None = None
    equipment: list[str] | None = None
    goal: Goal | None = None
    workout_days_per_week: int | None = Field(default=None, ge=1, le=7)
    session_minutes: int | None = Field(default=None, ge=15, le=150)
    workout_time: Literal["morning", "afternoon", "evening", "flexible"] | None = None
    dietary_pattern: DietaryPattern | None = None
    allergies: list[str] | None = None
    restrictions: list[str] | None = None
    available_foods: list[str] | None = None
    preferred_foods: list[str] | None = None
    disliked_foods: list[str] | None = None
    budget: Literal["low", "medium", "high"] | None = None
    cooking_minutes: int | None = Field(default=None, ge=0, le=180)
    meals_per_day: int | None = Field(default=None, ge=2, le=6)

    @field_validator("allergies", "restrictions", "available_foods", "preferred_foods", "disliked_foods")
    @classmethod
    def _lists(cls, v: list[str] | None) -> list[str] | None:
        return None if v is None else _clean_list(v)

    @field_validator("equipment")
    @classmethod
    def _equipment(cls, v: list[str] | None) -> list[str] | None:
        return None if v is None else OnboardingIn._equipment(v)


class ProfileOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    age: int
    sex: str | None
    height_cm: float
    weight_kg: float
    target_weight_kg: float | None
    waist_cm: float | None
    activity_level: str
    occupation: str | None
    experience: str
    equipment: list[str]
    goal: str
    workout_days_per_week: int
    session_minutes: int
    workout_time: str | None
    wake_time: str | None
    sleep_time: str | None
    dietary_pattern: str
    allergies: list[str]
    restrictions: list[str]
    available_foods: list[str]
    preferred_foods: list[str]
    disliked_foods: list[str]
    budget: str | None
    cooking_minutes: int
    meals_per_day: int


class BodyFatOut(BaseModel):
    percent: float
    low: float
    high: float
    method: str


class TargetsOut(BaseModel):
    bmr: int
    tdee: int
    calorie_target: int
    calorie_adjustment: int
    calorie_floor: int
    floor_applied: bool
    expected_kg_per_week: float
    protein_g: int
    carbs_g: int
    fat_g: int
    fiber_g: int
    water_ml: int


class FitnessSummaryOut(BaseModel):
    """The 'initial fitness profile' shown at the end of onboarding and on the dashboard."""

    bmi: float
    bmi_category: str
    body_fat: BodyFatOut | None
    targets: TargetsOut
    weeks_to_target: float | None
    recommended_plan: str
    warnings: list[str]
    disclaimer: str
