import os
import uuid

os.environ["DATABASE_URL"] = os.environ.get("TEST_DATABASE_URL", "postgresql+asyncpg://fit:fit@localhost:5432/fitness_test")
os.environ["AI_PROVIDER"] = "mock"
os.environ["ENVIRONMENT"] = "test"
os.environ["JWT_SECRET"] = "test-secret-test-secret-test-secret-00"

import httpx  # noqa: E402
import pytest  # noqa: E402
from sqlalchemy import text  # noqa: E402

from app.core.db import Base, SessionLocal, engine  # noqa: E402
from app.domains.nutrition.service import seed_foods  # noqa: E402
from app.domains.training.service import seed_exercises  # noqa: E402
from app.main import app  # noqa: E402


@pytest.fixture(scope="session", autouse=True)
async def database():
    async with engine.begin() as conn:
        await conn.execute(text("CREATE EXTENSION IF NOT EXISTS pg_trgm"))
        await conn.run_sync(Base.metadata.drop_all)
        await conn.run_sync(Base.metadata.create_all)
    async with SessionLocal() as db:
        await seed_foods(db)
        await seed_exercises(db)
    yield
    await engine.dispose()


@pytest.fixture
async def client():
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as c:
        yield c


ONBOARDING = {
    "name": "Ayush", "age": 26, "sex": "male", "height_cm": 175, "weight_kg": 82, "target_weight_kg": 74, "waist_cm": 92,
    "activity_level": "light", "occupation": "desk", "experience": "beginner", "equipment": ["dumbbells"],
    "goal": "fat_loss", "workout_days_per_week": 3, "session_minutes": 45, "workout_time": "evening",
    "wake_time": "07:00", "sleep_time": "23:00", "dietary_pattern": "non_vegetarian", "allergies": [], "restrictions": [],
    "available_foods": ["egg_whole", "oats", "rice_white_cooked", "dal_cooked", "chicken_breast_cooked", "banana", "guava",
                        "mixed_vegetables", "roti", "curd", "milk_toned"],
    "preferred_foods": ["chicken_breast_cooked"], "disliked_foods": [], "budget": "low", "cooking_minutes": 30, "meals_per_day": 4,
}


async def make_user(client: httpx.AsyncClient, onboard: bool = True, **overrides) -> dict:
    email = f"u{uuid.uuid4().hex[:10]}@example.com"
    r = await client.post("/api/auth/register", json={"name": "Test", "email": email, "password": "secret123"})
    assert r.status_code == 201, r.text
    headers = {"Authorization": f"Bearer {r.json()['access_token']}"}
    if onboard:
        r = await client.put("/api/profile/onboarding", json={**ONBOARDING, **overrides}, headers=headers)
        assert r.status_code == 200, r.text
    return {"headers": headers, "email": email, "cookies": dict(client.cookies)}


@pytest.fixture
async def user(client):
    return await make_user(client)
