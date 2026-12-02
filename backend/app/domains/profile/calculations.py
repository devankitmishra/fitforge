"""Pure fitness formulas. No I/O here, so every function is trivially unit-testable.

All outputs are *estimates*. They are population formulas with real error bars
(BMR equations are typically within ~10% for most people; body-fat formulas
within ~±4-5 percentage points). The API surfaces this uncertainty to the UI.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass
from enum import StrEnum


class Sex(StrEnum):
    male = "male"
    female = "female"


class ActivityLevel(StrEnum):
    sedentary = "sedentary"  # little or no exercise
    light = "light"  # 1-3 sessions/week
    moderate = "moderate"  # 3-5 sessions/week
    active = "active"  # 6-7 sessions/week
    very_active = "very_active"  # hard daily training or physical job + training


class Occupation(StrEnum):
    desk = "desk"
    mixed = "mixed"
    standing = "standing"
    manual = "manual"


class Goal(StrEnum):
    weight_loss = "weight_loss"
    fat_loss = "fat_loss"  # lose fat while keeping muscle
    muscle_gain = "muscle_gain"
    maintenance = "maintenance"
    general_fitness = "general_fitness"
    strength = "strength"
    endurance = "endurance"


ACTIVITY_MULTIPLIER = {
    ActivityLevel.sedentary: 1.2,
    ActivityLevel.light: 1.375,
    ActivityLevel.moderate: 1.55,
    ActivityLevel.active: 1.725,
    ActivityLevel.very_active: 1.9,
}
# Non-exercise activity from the job. Small on purpose so it doesn't double count.
OCCUPATION_BONUS = {Occupation.desk: 0.0, Occupation.mixed: 0.05, Occupation.standing: 0.075, Occupation.manual: 0.15}

PROTEIN_G_PER_KG = {
    Goal.weight_loss: 1.6,
    Goal.fat_loss: 2.0,
    Goal.muscle_gain: 1.8,
    Goal.strength: 1.8,
    Goal.maintenance: 1.4,
    Goal.general_fitness: 1.4,
    Goal.endurance: 1.4,
}
MIN_CALORIES = {Sex.male: 1500, Sex.female: 1200, None: 1350}
KCAL_PER_KG = 7700  # energy in ~1 kg of body-weight change (approximation)


def bmi(weight_kg: float, height_cm: float) -> float:
    m = height_cm / 100
    return round(weight_kg / (m * m), 1)


def bmi_category(value: float) -> str:
    if value < 18.5:
        return "underweight"
    if value < 25:
        return "normal"
    if value < 30:
        return "overweight"
    return "obese"


def bmr_mifflin(weight_kg: float, height_cm: float, age: int, sex: Sex | None) -> float:
    """Mifflin-St Jeor. Without sex we use the midpoint of the two constants (+5 / -161)."""
    base = 10 * weight_kg + 6.25 * height_cm - 5 * age
    const = {Sex.male: 5, Sex.female: -161}.get(sex, -78)
    return base + const


def activity_multiplier(level: ActivityLevel, occupation: Occupation | None) -> float:
    m = ACTIVITY_MULTIPLIER[level] + OCCUPATION_BONUS.get(occupation, 0.0)
    return min(m, 1.9)


def body_fat_estimate(
    *, height_cm: float, weight_kg: float, age: int, sex: Sex | None, waist_cm: float | None
) -> dict | None:
    """Relative Fat Mass (needs waist) else Deurenberg BMI formula. Needs sex for both."""
    if sex is None:
        return None
    female = 1 if sex == Sex.female else 0
    if waist_cm:
        value = 64 - 20 * (height_cm / waist_cm) + 12 * female
        method, margin = "Relative Fat Mass (height and waist)", 4.0
    else:
        value = 1.2 * bmi(weight_kg, height_cm) + 0.23 * age - 10.8 * (1 - female) - 5.4
        method, margin = "Deurenberg (BMI, age, sex)", 5.0
    value = max(3.0, min(value, 60.0))
    return {
        "percent": round(value, 1),
        "low": round(max(3.0, value - margin), 1),
        "high": round(value + margin, 1),
        "method": method,
    }


def reference_weight(weight_kg: float, height_cm: float, target_weight_kg: float | None) -> float:
    """Protein is dosed on a lean-ish reference weight for people with obesity (BMI >= 30)."""
    if bmi(weight_kg, height_cm) < 30:
        return weight_kg
    bmi25 = 25 * (height_cm / 100) ** 2
    return round(max(target_weight_kg or 0, bmi25), 1)


def calorie_adjustment(goal: Goal, tdee: float, weight_kg: float) -> tuple[float, float]:
    """Returns (kcal/day adjustment, expected kg/week change). Conservative on purpose."""
    if goal in (Goal.weight_loss, Goal.fat_loss):
        rate = 0.005 if goal == Goal.weight_loss else 0.004  # % body weight per week
        cap_pct = 0.25 if goal == Goal.weight_loss else 0.20
        deficit = min(weight_kg * rate * KCAL_PER_KG / 7, tdee * cap_pct, 750)
        return -round(deficit), -round(deficit * 7 / KCAL_PER_KG, 2)
    if goal == Goal.muscle_gain:
        surplus = max(150, min(tdee * 0.10, 350))
        return round(surplus), round(surplus * 7 / KCAL_PER_KG, 2)
    if goal == Goal.strength:
        surplus = round(tdee * 0.05)
        return surplus, round(surplus * 7 / KCAL_PER_KG, 2)
    return 0, 0.0


def water_target_ml(weight_kg: float, level: ActivityLevel) -> int:
    ml = weight_kg * 35 + (500 if level in (ActivityLevel.active, ActivityLevel.very_active) else 0)
    return int(round(ml / 250) * 250)


@dataclass
class Targets:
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

    def dict(self) -> dict:
        return asdict(self)


def compute_targets(
    *,
    weight_kg: float,
    height_cm: float,
    age: int,
    sex: Sex | None,
    activity_level: ActivityLevel,
    occupation: Occupation | None,
    goal: Goal,
    target_weight_kg: float | None = None,
) -> Targets:
    bmr = bmr_mifflin(weight_kg, height_cm, age, sex)
    tdee = bmr * activity_multiplier(activity_level, occupation)
    adj, rate = calorie_adjustment(goal, tdee, weight_kg)
    floor = max(MIN_CALORIES[sex], round(bmr))
    raw_target = tdee + adj
    target = max(raw_target, floor)
    floor_applied = target > raw_target
    if floor_applied:
        adj = target - tdee
        rate = round(adj * 7 / KCAL_PER_KG, 2)
    target = int(round(target / 10) * 10)

    ref = reference_weight(weight_kg, height_cm, target_weight_kg)
    protein = round(PROTEIN_G_PER_KG[goal] * ref)
    fat = max(round(target * 0.27 / 9), round(0.6 * ref))
    carbs = round((target - protein * 4 - fat * 9) / 4)
    if carbs < 50:  # keep a sensible carb floor by trimming fat towards its minimum
        fat = max(round(0.6 * ref), round((target - protein * 4 - 50 * 4) / 9))
        carbs = max(0, round((target - protein * 4 - fat * 9) / 4))

    return Targets(
        bmr=round(bmr),
        tdee=round(tdee),
        calorie_target=target,
        calorie_adjustment=round(adj),
        calorie_floor=floor,
        floor_applied=floor_applied,
        expected_kg_per_week=rate,
        protein_g=protein,
        carbs_g=carbs,
        fat_g=fat,
        fiber_g=round(14 * target / 1000),
        water_ml=water_target_ml(weight_kg, activity_level),
    )


def weeks_to_target(weight_kg: float, target_kg: float | None, kg_per_week: float) -> float | None:
    if not target_kg or kg_per_week == 0:
        return None
    diff = target_kg - weight_kg
    if diff * kg_per_week <= 0:  # moving in the wrong direction for this goal
        return None
    return round(abs(diff / kg_per_week), 1)


def goal_consistency_warning(goal: Goal, weight_kg: float, target_kg: float | None) -> str | None:
    if not target_kg:
        return None
    if goal in (Goal.weight_loss, Goal.fat_loss) and target_kg >= weight_kg:
        return "Your target weight is not below your current weight, but your goal is weight/fat loss."
    if goal == Goal.muscle_gain and target_kg < weight_kg - 1:
        return "Your target weight is below your current weight, but your goal is muscle gain."
    return None
