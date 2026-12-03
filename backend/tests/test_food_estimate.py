import json

import httpx
import pytest
from pydantic import ValidationError

from app.core.config import Settings
from app.domains.ai.food_estimate import SCHEMA, NutritionPer100g, scale_estimate
from app.domains.ai.gateway import LLMClient


async def test_gemini_structured_food_estimate():
    nutrition = {
        "kcal": 160, "kcal_low": 140, "kcal_high": 190, "protein": 8, "carbs": 20, "fat": 6, "fiber": 3,
        "notes": "Cooked with a little oil.",
    }

    def handler(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content)
        assert body["generationConfig"]["responseMimeType"] == "application/json"
        assert body["generationConfig"]["responseSchema"]["required"]
        return httpx.Response(200, json={
            "candidates": [{"content": {"parts": [{"text": json.dumps(nutrition)}]}}],
            "usageMetadata": {"promptTokenCount": 20, "candidatesTokenCount": 10},
        })

    client = LLMClient(
        Settings(ai_provider="gemini", gemini_api_key="test", gemini_model="gemini-test"),
        transport=httpx.MockTransport(handler),
    )
    data, usage = await client.complete_json(
        system="Estimate nutrition.",
        prompt='{"food":"poha"}',
        schema=SCHEMA,
        schema_name="food_nutrition_estimate",
    )

    assert NutritionPer100g.model_validate(data).kcal == 160
    assert usage.output_tokens == 10


def test_food_estimate_scales_nutrients_and_calorie_range_by_portion():
    per_100g = NutritionPer100g(
        kcal=160, kcal_low=140, kcal_high=190, protein=8, carbs=20, fat=6, fiber=3, notes="Cooked with a little oil."
    )

    estimate = scale_estimate("Homemade poha", 150, per_100g)

    assert estimate.name == "Homemade poha"
    assert estimate.grams == 150
    assert estimate.kcal == 240
    assert estimate.kcal_low == 210
    assert estimate.kcal_high == 285
    assert estimate.protein == 12
    assert estimate.disclaimer


def test_food_estimate_rejects_calories_outside_its_range():
    with pytest.raises(ValidationError):
        NutritionPer100g(
            kcal=160, kcal_low=170, kcal_high=190, protein=8, carbs=20, fat=6, fiber=3, notes=""
        )
