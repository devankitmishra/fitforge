import logging
from datetime import date

from sqlalchemy import or_, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.errors import AppError, NotFound
from app.data.foods import STAPLES
from app.domains.ai.gateway import AIUnavailable, get_llm
from app.domains.nutrition import meal_planner as mp
from app.domains.nutrition.models import (
    Food,
    FoodLog,
    MealPlan,
    MealPlanMeal,
    Recipe,
    RecipeItem,
)
from app.domains.nutrition.service import is_food_allowed
from app.domains.profile.models import Profile
from app.domains.profile.service import targets_for

log = logging.getLogger(__name__)


def food_dict(f: Food) -> dict:
    return {"id": f.id, "slug": f.slug, "name": f.name, "category": f.category, "kcal": f.kcal, "protein": f.protein,
            "carbs": f.carbs, "fat": f.fat, "fiber": f.fiber, "diet": f.diet, "allergens": f.allergens, "units": f.units}


async def food_pool(db: AsyncSession, profile: Profile) -> tuple[dict[str, dict], dict[str, dict]]:
    """Returns (eligible pool, all visible foods by slug)."""
    rows = await db.scalars(select(Food).where(or_(Food.owner_user_id.is_(None), Food.owner_user_id == profile.user_id)))
    foods = {f.slug: food_dict(f) for f in rows}

    def allowed(f):
        return is_food_allowed(f, profile.dietary_pattern, profile.allergies, profile.restrictions)

    pool = mp.eligible_foods(foods, profile.available_foods, allowed, profile.disliked_foods, STAPLES)
    return pool, foods


def day_targets(profile: Profile) -> mp.DayTargets:
    t = targets_for(profile)
    return mp.DayTargets(kcal=t.calorie_target, protein=t.protein_g, carbs=t.carbs_g, fat=t.fat_g, fiber=t.fiber_g)


def _check_pool(pool: dict[str, dict]) -> None:
    has_protein = any(s in pool for s in mp.ROLES["protein_main"] | mp.ROLES["protein_breakfast"])
    has_carb = any(s in pool for s in mp.ROLES["carb_main"] | mp.ROLES["carb_breakfast"])
    if not (has_protein and has_carb):
        raise AppError(
            "Add at least one protein food (e.g. dal, eggs, paneer) and one carb staple (e.g. rice, roti, oats) to your available foods.",
            "not_enough_foods", 422,
        )


async def generate(db: AsyncSession, profile: Profile, kind: str, use_ai: bool) -> MealPlan:
    pool, _ = await food_pool(db, profile)
    _check_pool(pool)
    t = day_targets(profile)
    slots = mp.slots_for(profile.meals_per_day)
    n_days = 7 if kind == "weekly" else 1
    preferred = {mp.COOKED_EQUIVALENT.get(s, s) for s in profile.preferred_foods}
    source, notes_prefix = "rules", []

    days: list[list[dict]] | None = None
    if use_ai and get_settings().ai_provider != "mock":
        from app.domains.ai.meal_ai import propose_days

        ctx = (f"diet {profile.dietary_pattern}; dislikes {', '.join(profile.disliked_foods) or 'none'}; "
               f"cooking time {profile.cooking_minutes} min; budget {profile.budget or 'not given'}; "
               f"preferred {', '.join(profile.preferred_foods) or 'none'}")
        try:
            days = await propose_days(db, get_llm(), user_id=profile.user_id, pool=pool, targets=t, slots=slots, n_days=n_days, profile_context=ctx)
            source = "ai"
        except AIUnavailable:
            notes_prefix.append("The AI planner was unavailable, so this plan was built by the rule-based planner.")
    if days is None:
        days = [mp.plan_day(d, t, slots, pool, preferred) for d in range(n_days)]

    await db.execute(update(MealPlan).where(MealPlan.user_id == profile.user_id, MealPlan.status == "active").values(status="archived"))
    plan = MealPlan(
        user_id=profile.user_id, kind=kind, start_date=date.today(), days=n_days, source=source,
        targets={"kcal": t.kcal, "protein": t.protein, "carbs": t.carbs, "fat": t.fat, "fiber": t.fiber},
        notes="\n".join(notes_prefix + mp.plan_notes(days, t, pool)),
    )
    for d in days:
        for m in d:
            plan.meals.append(MealPlanMeal(
                day_index=m["day_index"], position=m["position"], slot=m["slot"], name=m["name"], items=m["items"],
                **{n: m[n] for n in mp.NUTRIENTS},
            ))
    db.add(plan)
    await db.commit()
    return await db.scalar(select(MealPlan).where(MealPlan.id == plan.id))


async def get_meal(db: AsyncSession, user_id: int, meal_id: int) -> MealPlanMeal:
    meal = await db.scalar(select(MealPlanMeal).join(MealPlan).where(MealPlanMeal.id == meal_id, MealPlan.user_id == user_id))
    if meal is None:
        raise NotFound("Meal")
    return meal


def meal_dict(m: MealPlanMeal) -> dict:
    return {"id": m.id, "slot": m.slot, "name": m.name, "items": m.items, **{n: getattr(m, n) for n in mp.NUTRIENTS}}


def apply(meal: MealPlanMeal, new: dict) -> None:
    meal.name, meal.items = new["name"], new["items"]
    for n in mp.NUTRIENTS:
        setattr(meal, n, new[n])


async def set_items(db: AsyncSession, profile: Profile, meal: MealPlanMeal, items: list[dict], name: str | None) -> MealPlanMeal:
    """Replace a meal's items. Slugs must be eligible for this user; nutrition is recomputed from the DB."""
    pool, _ = await food_pool(db, profile)
    built = []
    for it in items:
        food = pool.get(it["slug"])
        if not food:
            raise AppError(f"'{it['slug']}' isn't in your available foods (or conflicts with your diet/allergies)", "food_not_allowed", 422)
        built.append(mp.item(food, float(it["grams"])))
    apply(meal, {"name": name or meal.name, "items": built, **mp.totals(built)})
    await db.commit()
    return meal


async def log_meal(db: AsyncSession, user_id: int, meal: MealPlanMeal, day: date) -> list[FoodLog]:
    slot = meal.slot if meal.slot in ("breakfast", "lunch", "dinner") else "snack"
    logs = [
        FoodLog(user_id=user_id, logged_on=day, meal=slot, food_id=i["food_id"], name=i["name"], quantity=i["quantity"],
                unit=i["unit"], grams=i["grams"], method="plan", **{n: i[n] for n in mp.NUTRIENTS})
        for i in meal.items
    ]
    db.add_all(logs)
    await db.commit()
    return logs


async def save_meal(db: AsyncSession, user_id: int, meal: MealPlanMeal) -> Recipe:
    recipe = Recipe(user_id=user_id, kind="saved_meal", name=meal.name[:160], servings=1)
    for i in meal.items:
        recipe.items.append(RecipeItem(food_id=i["food_id"], quantity=i["grams"], unit="g", grams=i["grams"]))
    db.add(recipe)
    await db.commit()
    return recipe
