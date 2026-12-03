import json
from datetime import date

from fastapi import APIRouter, File, Form, UploadFile
from pydantic import BaseModel, Field, TypeAdapter, ValidationError
from sqlalchemy import delete, select

from app.core.deps import DB, OnboardedUser
from app.core.errors import AppError
from app.domains.ai import coach, food_estimate, food_vision
from app.domains.ai.jobs import get_job, job_out
from app.domains.ai.models import CoachMessage
from app.domains.nutrition.models import FoodLog
from app.domains.nutrition.schemas import FoodLogOut, LogEntryIn, Meal
from app.domains.nutrition.service import get_food, macros_for

router = APIRouter(prefix="/ai", tags=["ai"])


class ConfirmItem(BaseModel):
    food_id: int
    grams: float = Field(gt=0, le=3000)
    is_estimate: bool = True
    grams_low: float | None = None
    grams_high: float | None = None


class ConfirmIn(BaseModel):
    logged_on: date
    meal: Meal
    method: str = Field(default="image", pattern="^(image|combined)$")
    items: list[ConfirmItem] = Field(min_length=1, max_length=20)


class CoachIn(BaseModel):
    message: str = Field(min_length=1, max_length=1000)


@router.post("/food-image")
async def analyze_food_image(
    user: OnboardedUser, db: DB, image: UploadFile = File(...), known_items: str = Form(default="[]"),
):
    """Method B (photo only) or C (photo + known_items JSON: [{food_id, quantity, unit}]). Returns a draft to confirm."""
    if image.content_type not in ("image/jpeg", "image/png", "image/webp", "image/heic"):
        raise AppError("Upload a JPEG, PNG or WebP image", "invalid_image", 422)
    try:
        known = TypeAdapter(list[LogEntryIn]).validate_python(json.loads(known_items))
    except (json.JSONDecodeError, ValidationError) as e:
        raise AppError("known_items must be a JSON list of {food_id, quantity, unit}", "invalid_input", 422) from e
    return await food_vision.analyze(db, user.id, await image.read(), known)


@router.post("/food-estimate", response_model=food_estimate.FoodEstimateResponse)
async def estimate_food(body: food_estimate.FoodEstimateRequest, user: OnboardedUser, db: DB):
    return await food_estimate.estimate_food(db, user.id, body)


@router.post("/food-image/confirm", response_model=list[FoodLogOut], status_code=201)
async def confirm_food_image(body: ConfirmIn, user: OnboardedUser, db: DB):
    """Saves the user-reviewed items. Estimated items keep their kcal range for honest reporting."""
    logs = []
    for it in body.items:
        food = await get_food(db, user.id, it.food_id)
        m = macros_for(food, it.grams)
        low = macros_for(food, it.grams_low)["kcal"] if it.is_estimate and it.grams_low else None
        high = macros_for(food, it.grams_high)["kcal"] if it.is_estimate and it.grams_high else None
        logs.append(FoodLog(
            user_id=user.id, logged_on=body.logged_on, meal=body.meal, food_id=food.id, name=food.name, quantity=it.grams,
            unit="g", grams=it.grams, method=body.method, is_estimate=it.is_estimate, kcal_low=low, kcal_high=high, **m,
        ))
    db.add_all(logs)
    await db.commit()
    return logs


@router.get("/jobs/{job_id}")
async def job_status(job_id: int, user: OnboardedUser, db: DB):
    return job_out(await get_job(db, user.id, job_id))


@router.post("/coach")
async def ask_coach(body: CoachIn, user: OnboardedUser, db: DB):
    msg = await coach.ask(db, user.id, body.message.strip())
    return {"id": msg.id, "role": msg.role, "content": msg.content, "tools_used": msg.tools_used, "created_at": msg.created_at}


@router.get("/coach/history")
async def coach_history(user: OnboardedUser, db: DB, limit: int = 50):
    rows = await db.scalars(select(CoachMessage).where(CoachMessage.user_id == user.id).order_by(CoachMessage.id.desc()).limit(min(limit, 200)))
    return [{"id": m.id, "role": m.role, "content": m.content, "tools_used": m.tools_used, "created_at": m.created_at} for m in reversed(list(rows))]


@router.delete("/coach/history", status_code=204)
async def clear_history(user: OnboardedUser, db: DB):
    await db.execute(delete(CoachMessage).where(CoachMessage.user_id == user.id))
    await db.commit()
