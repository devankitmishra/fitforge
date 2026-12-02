from datetime import date

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import NotFound
from app.domains.auth.models import User
from app.domains.metrics.models import BodyMetric
from app.domains.profile import calculations as calc
from app.domains.profile.models import Profile
from app.domains.profile.schemas import OnboardingIn, ProfileUpdate

DISCLAIMER = (
    "These numbers are estimates from population formulas, not medical measurements. "
    "Expect roughly ±10% on calorie estimates and ±4-5 points on body fat. "
    "Talk to a doctor before big changes if you have a medical condition, are pregnant, or take medication."
)


async def get_profile(db: AsyncSession, user_id: int) -> Profile:
    profile = await db.get(Profile, user_id)
    if profile is None:
        raise NotFound("Profile")
    return profile


async def complete_onboarding(db: AsyncSession, user: User, data: OnboardingIn) -> Profile:
    values = data.model_dump(exclude={"name"})
    values["sex"] = data.sex.value if data.sex else None
    for key in ("activity_level", "occupation", "goal"):
        if values.get(key) is not None:
            values[key] = getattr(data, key).value

    profile = await db.get(Profile, user.id)
    if profile is None:
        profile = Profile(user_id=user.id, **values)
        db.add(profile)
    else:  # re-running onboarding overwrites answers
        for k, v in values.items():
            setattr(profile, k, v)

    user.name = data.name.strip()
    user.onboarding_complete = True
    await upsert_weight(db, user.id, date.today(), data.weight_kg, data.waist_cm, commit=False)
    await db.commit()
    await db.refresh(profile)
    return profile


async def update_profile(db: AsyncSession, user_id: int, data: ProfileUpdate) -> Profile:
    profile = await get_profile(db, user_id)
    for k, v in data.model_dump(exclude_unset=True).items():
        setattr(profile, k, v.value if hasattr(v, "value") else v)
    await db.commit()
    await db.refresh(profile)
    return profile


async def upsert_weight(
    db: AsyncSession, user_id: int, day: date, weight_kg: float | None, waist_cm: float | None = None, commit: bool = True
) -> None:
    values = {"user_id": user_id, "measured_on": day, "weight_kg": weight_kg, "waist_cm": waist_cm}
    stmt = insert(BodyMetric).values(**values)
    update_cols = {k: stmt.excluded[k] for k in ("weight_kg", "waist_cm") if values[k] is not None}
    stmt = stmt.on_conflict_do_update(constraint="uq_body_metrics_user_day", set_=update_cols) if update_cols else stmt.on_conflict_do_nothing()
    await db.execute(stmt)
    if commit:
        await db.commit()


async def sync_current_weight(db: AsyncSession, user_id: int) -> None:
    """Mirror the most recent logged weight/waist onto the profile (targets depend on it)."""
    profile = await get_profile(db, user_id)
    latest_w = await db.scalar(
        select(BodyMetric.weight_kg)
        .where(BodyMetric.user_id == user_id, BodyMetric.weight_kg.is_not(None))
        .order_by(BodyMetric.measured_on.desc())
        .limit(1)
    )
    latest_waist = await db.scalar(
        select(BodyMetric.waist_cm)
        .where(BodyMetric.user_id == user_id, BodyMetric.waist_cm.is_not(None))
        .order_by(BodyMetric.measured_on.desc())
        .limit(1)
    )
    if latest_w:
        profile.weight_kg = latest_w
    if latest_waist:
        profile.waist_cm = latest_waist
    await db.commit()


def targets_for(profile: Profile) -> calc.Targets:
    return calc.compute_targets(
        weight_kg=profile.weight_kg,
        height_cm=profile.height_cm,
        age=profile.age,
        sex=calc.Sex(profile.sex) if profile.sex else None,
        activity_level=calc.ActivityLevel(profile.activity_level),
        occupation=calc.Occupation(profile.occupation) if profile.occupation else None,
        goal=calc.Goal(profile.goal),
        target_weight_kg=profile.target_weight_kg,
    )


def recommended_plan_type(profile: Profile) -> str:
    """Maps goal + equipment to one of the plan templates in training/plans.py."""
    eq = set(profile.equipment or [])
    gym = bool(eq & {"full_gym", "machines", "barbell", "cables"})
    goal = profile.goal
    if profile.experience == "beginner" and goal in ("general_fitness", "weight_loss", "maintenance"):
        return "beginner_gym" if gym else "beginner_home"
    return {
        "weight_loss": "weight_loss",
        "fat_loss": "fat_loss_muscle_retention",
        "muscle_gain": "lean_muscle",
        "maintenance": "muscle_maintenance",
        "general_fitness": "gym_general" if gym else "home_general",
        "strength": "strength",
        "endurance": "endurance",
    }[goal]


def fitness_summary(profile: Profile) -> dict:
    sex = calc.Sex(profile.sex) if profile.sex else None
    t = targets_for(profile)
    value = calc.bmi(profile.weight_kg, profile.height_cm)
    warnings: list[str] = []
    if w := calc.goal_consistency_warning(calc.Goal(profile.goal), profile.weight_kg, profile.target_weight_kg):
        warnings.append(w)
    if t.floor_applied:
        warnings.append(
            f"Your calorie target was raised to a safe minimum of {t.calorie_floor} kcal, so progress will be slower than the standard rate."
        )
    if sex is None:
        warnings.append("Without sex we use an averaged BMR formula and cannot estimate body fat.")
    if value < 18.5 and profile.goal in ("weight_loss", "fat_loss"):
        warnings.append("Your BMI is in the underweight range. Weight loss is not recommended; please consult a doctor.")
    if calc.bmi_category(value) in ("overweight", "obese"):
        warnings.append("For South Asian adults, health risk starts at lower BMI cut-offs (23 and 27.5).")
    return {
        "bmi": value,
        "bmi_category": calc.bmi_category(value),
        "body_fat": calc.body_fat_estimate(
            height_cm=profile.height_cm, weight_kg=profile.weight_kg, age=profile.age, sex=sex, waist_cm=profile.waist_cm
        ),
        "targets": t.dict(),
        "weeks_to_target": calc.weeks_to_target(profile.weight_kg, profile.target_weight_kg, t.expected_kg_per_week),
        "recommended_plan": recommended_plan_type(profile),
        "warnings": warnings,
        "disclaimer": DISCLAIMER,
    }
