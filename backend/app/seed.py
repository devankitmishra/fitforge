"""Seed the shared catalogues (idempotent). Usage: python -m app.seed"""

import asyncio

from app.core.db import SessionLocal
from app.domains.nutrition.service import seed_foods
from app.domains.training.service import seed_exercises
from app.models import import_all_models


async def main() -> None:
    import_all_models()
    async with SessionLocal() as db:
        foods = await seed_foods(db)
        exercises = await seed_exercises(db)
    print(f"Seeded {foods} foods and {exercises} exercises")


if __name__ == "__main__":
    asyncio.run(main())
