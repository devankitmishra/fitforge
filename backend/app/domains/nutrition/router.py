from datetime import date

from fastapi import APIRouter, Query
from sqlalchemy import select

from app.core.deps import DB, CurrentUser, OnboardedUser
from app.domains.nutrition import service
from app.domains.nutrition.models import Recipe
from app.domains.nutrition.schemas import (
    CustomFoodIn,
    DiaryOut,
    EstimatedFoodLogIn,
    FoodLogOut,
    FoodOut,
    LogIn,
    LogRecipeIn,
    LogUpdate,
    Macros,
    RecipeIn,
    RecipeOut,
)
from app.domains.profile.service import get_profile, targets_for

router = APIRouter(tags=["nutrition"])


@router.get("/foods", response_model=list[FoodOut])
async def search_foods(user: CurrentUser, db: DB, q: str = "", category: str | None = None, limit: int = Query(20, ge=1, le=200)):
    """Available before onboarding is complete so the wizard can pick foods."""
    return await service.search_foods(db, user.id, q, limit, category)


@router.post("/foods", response_model=FoodOut, status_code=201)
async def create_food(body: CustomFoodIn, user: OnboardedUser, db: DB):
    return await service.create_custom_food(db, user.id, body)


@router.get("/foods/barcode/{barcode}", response_model=FoodOut)
async def barcode(barcode: str, user: OnboardedUser, db: DB):
    return await service.lookup_barcode(db, barcode)


@router.get("/diary/{day}", response_model=DiaryOut)
async def diary(day: date, user: OnboardedUser, db: DB):
    logs = await service.logs_for_day(db, user.id, day)
    t = targets_for(await get_profile(db, user.id))
    targets = Macros(kcal=t.calorie_target, protein=t.protein_g, carbs=t.carbs_g, fat=t.fat_g, fiber=t.fiber_g)
    groups = []
    for meal in service.MEALS:
        entries = [entry for entry in logs if entry.meal == meal]
        groups.append({"meal": meal, "entries": entries, "totals": service.sum_macros(entries)})
    totals = service.sum_macros(logs)
    remaining = Macros(**{k: round(getattr(targets, k) - getattr(totals, k), 1) for k in service.NUTRIENTS})
    return {"day": day, "meals": groups, "totals": totals, "targets": targets, "remaining": remaining,
            "has_estimates": any(entry.is_estimate for entry in logs)}


@router.post("/diary", response_model=list[FoodLogOut], status_code=201)
async def log_food(body: LogIn, user: OnboardedUser, db: DB):
    return await service.log_food(db, user.id, body)


@router.post("/diary/estimated", response_model=FoodLogOut, status_code=201)
async def log_estimated_food(body: EstimatedFoodLogIn, user: OnboardedUser, db: DB):
    return await service.log_estimated_food(db, user.id, body)


@router.patch("/diary/entries/{log_id}", response_model=FoodLogOut)
async def update_entry(log_id: int, body: LogUpdate, user: OnboardedUser, db: DB):
    return await service.update_log(db, user.id, log_id, body)


@router.delete("/diary/entries/{log_id}", status_code=204)
async def delete_entry(log_id: int, user: OnboardedUser, db: DB):
    await service.delete_log(db, user.id, log_id)


@router.get("/recipes", response_model=list[RecipeOut])
async def list_recipes(user: OnboardedUser, db: DB, kind: str | None = None):
    stmt = select(Recipe).where(Recipe.user_id == user.id).order_by(Recipe.updated_at.desc())
    if kind:
        stmt = stmt.where(Recipe.kind == kind)
    return [service.recipe_out(r) for r in await db.scalars(stmt)]


@router.post("/recipes", response_model=RecipeOut, status_code=201)
async def create_recipe(body: RecipeIn, user: OnboardedUser, db: DB):
    return service.recipe_out(await service.create_recipe(db, user.id, body))


@router.delete("/recipes/{recipe_id}", status_code=204)
async def delete_recipe(recipe_id: int, user: OnboardedUser, db: DB):
    recipe = await service.get_recipe(db, user.id, recipe_id)
    await db.delete(recipe)
    await db.commit()


@router.post("/recipes/{recipe_id}/log", response_model=FoodLogOut, status_code=201)
async def log_recipe(recipe_id: int, body: LogRecipeIn, user: OnboardedUser, db: DB):
    return await service.log_recipe(db, user.id, recipe_id, body.logged_on, body.meal, body.servings)
