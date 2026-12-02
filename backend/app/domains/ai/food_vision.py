"""Image-based food estimation.

Pipeline: validate + downscale image (strips EXIF/GPS) -> vision model returns food names with a
gram RANGE -> names are matched to the food database -> nutrition ranges computed in code ->
user-specified quantities (combined mode) override detections -> user confirms before saving.
"""

from __future__ import annotations

import base64
import io
import time

from PIL import Image, UnidentifiedImageError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.errors import AppError
from app.domains.ai.gateway import get_llm, record_call
from app.domains.nutrition import service as nutrition
from app.domains.nutrition.schemas import LogEntryIn

SYSTEM = (
    "You identify foods in meal photos for a calorie-tracking app. List each distinct visible food or dish "
    "component using simple generic names (e.g. 'white rice cooked', 'dal', 'roti', 'boiled egg', 'mixed vegetables'). "
    "Estimate a realistic gram range for the visible portion (low and high) and your confidence 0-1. "
    "Hidden ingredients such as oil or ghee should be listed as 'cooking oil' with a range if the dish looks fried or oily. "
    "If the image contains no food, return an empty list."
)
SCHEMA = {
    "type": "object", "additionalProperties": False, "required": ["items", "notes"],
    "properties": {
        "items": {"type": "array", "items": {
            "type": "object", "additionalProperties": False,
            "required": ["name", "portion_description", "grams_low", "grams_high", "confidence"],
            "properties": {
                "name": {"type": "string"}, "portion_description": {"type": "string"},
                "grams_low": {"type": "number"}, "grams_high": {"type": "number"}, "confidence": {"type": "number"},
            },
        }},
        "notes": {"type": "string"},
    },
}
MOCK_DETECTION = {
    "items": [
        {"name": "White rice (cooked)", "portion_description": "about 1 katori", "grams_low": 130, "grams_high": 200, "confidence": 0.7},
        {"name": "Dal (cooked lentils, plain)", "portion_description": "1 small bowl", "grams_low": 120, "grams_high": 180, "confidence": 0.6},
        {"name": "Mixed vegetables (cooked)", "portion_description": "a side portion", "grams_low": 70, "grams_high": 130, "confidence": 0.5},
    ],
    "notes": "Demo mode: this is a sample detection, not a real analysis of your photo. Add an OpenAI or Gemini key in the backend .env to enable real image recognition.",
}
MIN_MATCH = 0.25


def prepare_image(raw: bytes) -> str:
    if len(raw) > get_settings().upload_max_bytes:
        raise AppError("Image is too large (max 6 MB)", "file_too_large", 413)
    try:
        img = Image.open(io.BytesIO(raw))
        img.verify()
        img = Image.open(io.BytesIO(raw)).convert("RGB")
    except (UnidentifiedImageError, OSError) as e:
        raise AppError("That file isn't a readable image", "invalid_image", 422) from e
    img.thumbnail((1024, 1024))
    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=85)  # re-encoding drops EXIF (incl. GPS location)
    return base64.b64encode(buf.getvalue()).decode()


async def analyze(db: AsyncSession, user_id: int, raw: bytes, known: list[LogEntryIn]) -> dict:
    image_b64 = prepare_image(raw)
    settings = get_settings()
    if settings.ai_provider == "mock":
        detection, mock = MOCK_DETECTION, True
    else:
        llm = get_llm()
        started = time.perf_counter()
        try:
            detection, usage = await llm.complete_json(
                system=SYSTEM, prompt="Identify the foods and portion ranges in this photo.", schema=SCHEMA,
                schema_name="food_detection", image_jpeg_b64=image_b64,
            )
        except Exception as e:
            await record_call(db, user_id=user_id, feature="food_image", client=llm, usage=None, started=started, error=str(e))
            raise
        await record_call(db, user_id=user_id, feature="food_image", client=llm, usage=usage, started=started)
        mock = False

    # 1) Exact items the user specified (combined mode) — these are authoritative.
    exact_rows = await nutrition.build_log_rows(db, user_id, known) if known else []
    exact_ids = {r["food_id"] for r in exact_rows}
    items = [{**r, "source": "user", "is_estimate": False, "grams_low": r["grams"], "grams_high": r["grams"],
              "kcal_low": r["kcal"], "kcal_high": r["kcal"], "confidence": 1.0, "detected_name": None} for r in exact_rows]

    # 2) Detected items, matched to the DB, with ranges.
    unmatched = []
    for d in detection.get("items", [])[:12]:
        lo, hi = sorted((max(float(d["grams_low"]), 1), max(float(d["grams_high"]), 1)))
        food, score = await nutrition.best_match(db, user_id, d["name"])
        if food is None or score < MIN_MATCH:
            unmatched.append(d["name"])
            continue
        if food.id in exact_ids:
            continue  # the user already told us the real quantity
        mid = (lo + hi) / 2
        m = nutrition.macros_for(food, mid)
        items.append({
            "food_id": food.id, "name": food.name, "detected_name": d["name"], "quantity": round(mid), "unit": "g",
            "grams": round(mid), "grams_low": round(lo), "grams_high": round(hi), **m,
            "kcal_low": nutrition.macros_for(food, lo)["kcal"], "kcal_high": nutrition.macros_for(food, hi)["kcal"],
            "confidence": round(min(max(float(d.get("confidence", 0.5)), 0), 1) * min(1.0, score + 0.3), 2),
            "source": "image", "is_estimate": True, "portion_description": d.get("portion_description"),
        })

    total_low = round(sum(i["kcal_low"] for i in items))
    total_high = round(sum(i["kcal_high"] for i in items))
    return {
        "mock": mock,
        "items": items,
        "unmatched": unmatched,
        "total_kcal_low": total_low,
        "total_kcal_high": total_high,
        "total_mid": nutrition.sum_macros(items).model_dump(),
        "notes": detection.get("notes", ""),
        "disclaimer": "Photo-based calories are rough estimates (often ±30% or more). Check the foods and quantities before saving.",
    }
