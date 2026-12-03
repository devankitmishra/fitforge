import logging
import re
from datetime import date

import httpx
from sqlalchemy import delete, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import AppError, NotFound
from app.core.redis import cache_get, cache_set
from app.data.foods import FOODS
from app.domains.nutrition.models import Food, FoodLog, Recipe, RecipeItem
from app.domains.nutrition.schemas import (
    CustomFoodIn,
    EstimatedFoodLogIn,
    LogEntryIn,
    LogIn,
    LogUpdate,
    Macros,
    RecipeIn,
)

log = logging.getLogger(__name__)
MEALS = ("breakfast", "lunch", "dinner", "snack")
NUTRIENTS = ("kcal", "protein", "carbs", "fat", "fiber")

# Which dietary patterns may eat which food "diet" tags.
ALLOWED_DIETS = {
    "vegan": {"vegan"},
    "vegetarian": {"vegan", "vegetarian"},
    "eggetarian": {"vegan", "vegetarian", "egg"},
    "pescatarian": {"vegan", "vegetarian", "egg", "fish"},
    "non_vegetarian": {"vegan", "vegetarian", "egg", "fish", "meat"},
}


# ---------- pure helpers ----------

def to_grams(food: Food, quantity: float, unit: str) -> float:
    unit = unit.strip().lower()
    if unit in ("g", "gram", "grams", "ml"):
        return quantity
    if unit not in (food.units or {}):
        options = ", ".join(["g", *sorted(food.units or {})])
        raise AppError(f"'{unit}' is not a unit for {food.name}. Use one of: {options}", "invalid_unit", 422)
    return quantity * food.units[unit]


def macros_for(food: Food, grams: float) -> dict[str, float]:
    f = grams / 100
    return {n: round(getattr(food, n) * f, 1) for n in NUTRIENTS}


def sum_macros(rows) -> Macros:
    total = {n: 0.0 for n in NUTRIENTS}
    for r in rows:
        for n in NUTRIENTS:
            total[n] += (r[n] if isinstance(r, dict) else getattr(r, n)) or 0
    return Macros(**{k: round(v, 1) for k, v in total.items()})


def is_food_allowed(food: Food | dict, dietary_pattern: str, allergies: list[str], restrictions: list[str]) -> bool:
    get = (lambda k: food[k]) if isinstance(food, dict) else (lambda k: getattr(food, k))
    if get("diet") not in ALLOWED_DIETS.get(dietary_pattern, ALLOWED_DIETS["non_vegetarian"]):
        return False
    blocked = {a.lower() for a in allergies} | {r.lower() for r in restrictions}
    if blocked & set(get("allergens") or []):
        return False
    name = get("name").lower()
    # Free-text restrictions/allergies ("mushroom", "no beef") also match by name.
    return not any(term.replace("no ", "").strip() in name for term in blocked if len(term) > 2)


# ---------- catalogue ----------

async def seed_foods(db: AsyncSession) -> int:
    existing = set(await db.scalars(select(Food.slug)))
    new = [Food(**f, source="curated") for f in FOODS if f["slug"] not in existing]
    db.add_all(new)
    await db.commit()
    return len(new)


def _visible(user_id: int):
    return or_(Food.owner_user_id.is_(None), Food.owner_user_id == user_id)


async def search_foods(db: AsyncSession, user_id: int, q: str, limit: int = 20, category: str | None = None) -> list[Food]:
    stmt = select(Food).where(_visible(user_id))
    if category:
        stmt = stmt.where(Food.category == category)
    q = q.strip()
    if q:
        sim = func.similarity(Food.name, q)
        stmt = stmt.where(or_(Food.name.ilike(f"%{q}%"), Food.slug.ilike(f"%{q}%"), sim > 0.2)).order_by(sim.desc())
    else:
        stmt = stmt.order_by(Food.category, Food.name)
    return list(await db.scalars(stmt.limit(limit)))


async def get_food(db: AsyncSession, user_id: int, food_id: int) -> Food:
    food = await db.scalar(select(Food).where(Food.id == food_id, _visible(user_id)))
    if food is None:
        raise NotFound("Food")
    return food


async def foods_by_slugs(db: AsyncSession, slugs: list[str]) -> dict[str, Food]:
    if not slugs:
        return {}
    return {f.slug: f for f in await db.scalars(select(Food).where(Food.slug.in_(slugs)))}


async def best_match(db: AsyncSession, user_id: int, name: str) -> tuple[Food | None, float]:
    """Fuzzy match a free-text food name (e.g. from an AI model) to the catalogue."""
    sim = func.similarity(Food.name, name)
    row = (
        await db.execute(select(Food, sim).where(_visible(user_id)).order_by(sim.desc()).limit(1))
    ).first()
    if not row:
        return None, 0.0
    return row[0], float(row[1])


async def create_custom_food(db: AsyncSession, user_id: int, data: CustomFoodIn) -> Food:
    if data.protein * 4 + data.carbs * 4 + data.fat * 9 > data.kcal * 1.25 + 20:
        raise AppError("Calories are too low for the macros you entered", "inconsistent_macros", 422)
    slug = f"u{user_id}_" + re.sub(r"[^a-z0-9]+", "_", data.name.lower()).strip("_")[:60]
    if await db.scalar(select(Food.id).where(Food.slug == slug)):
        raise AppError("You already have a custom food with this name", "conflict", 409)
    food = Food(**data.model_dump(), slug=slug, source="user", owner_user_id=user_id)
    db.add(food)
    await db.commit()
    await db.refresh(food)
    return food


async def lookup_barcode(db: AsyncSession, barcode: str) -> Food:
    """Open Food Facts lookup, cached in Redis and persisted as a catalogue food."""
    if not re.fullmatch(r"\d{8,14}", barcode):
        raise AppError("Barcode must be 8-14 digits", "invalid_barcode", 422)
    if food := await db.scalar(select(Food).where(Food.barcode == barcode)):
        return food
    data = await cache_get(f"off:{barcode}")
    if data is None:
        url = f"https://world.openfoodfacts.org/api/v2/product/{barcode}.json"
        try:
            async with httpx.AsyncClient(timeout=8, headers={"User-Agent": "FitForge/1.0"}) as client:
                resp = await client.get(url, params={"fields": "product_name,nutriments,allergens_tags"})
            data = resp.json() if resp.status_code == 200 else {}
        except httpx.HTTPError as e:
            raise AppError("Food database is unreachable right now", "upstream_unavailable", 503) from e
        await cache_set(f"off:{barcode}", data, ttl_seconds=7 * 86400)
    product = data.get("product") or {}
    n = product.get("nutriments") or {}
    if not product or "energy-kcal_100g" not in n:
        raise NotFound("Product with nutrition data")
    allergens = [a.split(":")[-1].replace("nuts", "tree_nut") for a in product.get("allergens_tags", [])]
    food = Food(
        slug=f"off_{barcode}",
        name=(product.get("product_name") or f"Product {barcode}")[:160],
        category="packaged",
        source="openfoodfacts",
        barcode=barcode,
        kcal=float(n.get("energy-kcal_100g", 0)),
        protein=float(n.get("proteins_100g", 0)),
        carbs=float(n.get("carbohydrates_100g", 0)),
        fat=float(n.get("fat_100g", 0)),
        fiber=float(n.get("fiber_100g", 0)),
        diet="vegetarian",  # unknown from OFF; conservative default
        allergens=allergens,
        units={},
    )
    db.add(food)
    await db.commit()
    await db.refresh(food)
    return food


# ---------- diary ----------

async def build_log_rows(db: AsyncSession, user_id: int, entries: list[LogEntryIn]) -> list[dict]:
    rows = []
    for e in entries:
        food = await get_food(db, user_id, e.food_id)
        grams = to_grams(food, e.quantity, e.unit)
        rows.append({"food_id": food.id, "name": food.name, "quantity": e.quantity, "unit": e.unit, "grams": grams, **macros_for(food, grams)})
    return rows


async def log_food(db: AsyncSession, user_id: int, data: LogIn, method: str = "manual") -> list[FoodLog]:
    rows = await build_log_rows(db, user_id, data.entries)
    logs = [
        FoodLog(
            user_id=user_id, logged_on=data.logged_on, meal=data.meal, method=method,
            is_social_event=data.is_social_event, note=data.note, **r,
        )
        for r in rows
    ]
    db.add_all(logs)
    await db.commit()
    return logs


async def log_estimated_food(db: AsyncSession, user_id: int, data: EstimatedFoodLogIn) -> FoodLog:
    entry = FoodLog(
        user_id=user_id,
        logged_on=data.logged_on,
        meal=data.meal,
        food_id=None,
        name=data.name,
        quantity=data.grams,
        unit="g",
        grams=data.grams,
        kcal=data.kcal,
        kcal_low=data.kcal_low,
        kcal_high=data.kcal_high,
        protein=data.protein,
        carbs=data.carbs,
        fat=data.fat,
        fiber=data.fiber,
        method="ai_estimate",
        is_estimate=True,
        is_social_event=data.is_social_event,
    )
    db.add(entry)
    await db.commit()
    await db.refresh(entry)
    return entry


async def get_log(db: AsyncSession, user_id: int, log_id: int) -> FoodLog:
    entry = await db.scalar(select(FoodLog).where(FoodLog.id == log_id, FoodLog.user_id == user_id))
    if entry is None:
        raise NotFound("Diary entry")
    return entry


async def update_log(db: AsyncSession, user_id: int, log_id: int, data: LogUpdate) -> FoodLog:
    entry = await get_log(db, user_id, log_id)
    if data.meal:
        entry.meal = data.meal
    if data.quantity or data.unit:
        if entry.food_id is None:
            if entry.method != "ai_estimate":
                raise AppError("This entry has no linked food, so its quantity can't be recalculated", "not_recalculable", 422)
            if data.unit and data.unit.strip().lower() not in ("g", "gram", "grams"):
                raise AppError("AI-estimated entries can only be adjusted in grams", "invalid_unit", 422)
            qty = data.quantity or entry.quantity
            factor = qty / entry.grams
            entry.quantity, entry.unit, entry.grams = qty, "g", qty
            for nutrient in NUTRIENTS:
                setattr(entry, nutrient, round(getattr(entry, nutrient) * factor, 1))
            if entry.kcal_low is not None:
                entry.kcal_low = round(entry.kcal_low * factor, 1)
            if entry.kcal_high is not None:
                entry.kcal_high = round(entry.kcal_high * factor, 1)
        else:
            food = await get_food(db, user_id, entry.food_id)
            qty, unit = data.quantity or entry.quantity, data.unit or entry.unit
            grams = to_grams(food, qty, unit)
            entry.quantity, entry.unit, entry.grams = qty, unit, grams
            for k, v in macros_for(food, grams).items():
                setattr(entry, k, v)
            entry.kcal_low = entry.kcal_high = None
            entry.is_estimate = False
    await db.commit()
    await db.refresh(entry)
    return entry


async def delete_log(db: AsyncSession, user_id: int, log_id: int) -> None:
    res = await db.execute(delete(FoodLog).where(FoodLog.id == log_id, FoodLog.user_id == user_id))
    if res.rowcount == 0:
        raise NotFound("Diary entry")
    await db.commit()


async def logs_for_day(db: AsyncSession, user_id: int, day: date) -> list[FoodLog]:
    stmt = select(FoodLog).where(FoodLog.user_id == user_id, FoodLog.logged_on == day).order_by(FoodLog.created_at)
    return list(await db.scalars(stmt))


async def daily_totals(db: AsyncSession, user_id: int, start: date, end: date) -> dict[date, dict]:
    """Per-day nutrient sums for [start, end]. Days without logs are absent."""
    stmt = (
        select(
            FoodLog.logged_on,
            *(func.sum(getattr(FoodLog, n)).label(n) for n in NUTRIENTS),
            func.bool_or(FoodLog.is_social_event).label("social"),
        )
        .where(FoodLog.user_id == user_id, FoodLog.logged_on.between(start, end))
        .group_by(FoodLog.logged_on)
    )
    return {r.logged_on: {**{n: round(getattr(r, n) or 0, 1) for n in NUTRIENTS}, "social": r.social} for r in await db.execute(stmt)}


# ---------- recipes / saved meals ----------

async def create_recipe(db: AsyncSession, user_id: int, data: RecipeIn) -> Recipe:
    recipe = Recipe(user_id=user_id, name=data.name, kind=data.kind, servings=data.servings, instructions=data.instructions)
    for it in data.items:
        food = await get_food(db, user_id, it.food_id)
        recipe.items.append(RecipeItem(food_id=food.id, quantity=it.quantity, unit=it.unit, grams=to_grams(food, it.quantity, it.unit)))
    db.add(recipe)
    await db.commit()
    return await get_recipe(db, user_id, recipe.id)


async def get_recipe(db: AsyncSession, user_id: int, recipe_id: int) -> Recipe:
    recipe = await db.scalar(select(Recipe).where(Recipe.id == recipe_id, Recipe.user_id == user_id))
    if recipe is None:
        raise NotFound("Recipe")
    return recipe


def recipe_out(recipe: Recipe) -> dict:
    rows = [macros_for(i.food, i.grams) for i in recipe.items]
    total = sum_macros(rows)
    per = Macros(**{k: round(v / recipe.servings, 1) for k, v in total.model_dump().items()})
    return {
        "id": recipe.id, "name": recipe.name, "kind": recipe.kind, "servings": recipe.servings,
        "instructions": recipe.instructions, "total": total, "per_serving": per,
        "items": [{"food_id": i.food_id, "name": i.food.name, "quantity": i.quantity, "unit": i.unit, "grams": i.grams} for i in recipe.items],
    }


async def log_recipe(db: AsyncSession, user_id: int, recipe_id: int, day: date, meal: str, servings: float) -> FoodLog:
    recipe = await get_recipe(db, user_id, recipe_id)
    out = recipe_out(recipe)
    f = servings
    per = out["per_serving"]
    grams = sum(i.grams for i in recipe.items) / recipe.servings * servings
    entry = FoodLog(
        user_id=user_id, logged_on=day, meal=meal, food_id=None, name=recipe.name, quantity=servings, unit="serving",
        grams=round(grams, 1), method="recipe", **{k: round(getattr(per, k) * f, 1) for k in NUTRIENTS},
    )
    db.add(entry)
    await db.commit()
    await db.refresh(entry)
    return entry
