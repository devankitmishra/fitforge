from contextlib import asynccontextmanager

from fastapi import APIRouter, FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import get_settings
from app.core.errors import register_error_handlers
from app.core.logging import RequestLogMiddleware, configure_logging
from app.domains.ai.router import router as ai_router
from app.domains.analytics.router import router as analytics_router
from app.domains.auth.router import router as auth_router
from app.domains.budget.router import router as budget_router
from app.domains.metrics.router import router as metrics_router
from app.domains.nutrition.plans_router import router as meal_plans_router
from app.domains.nutrition.router import router as nutrition_router
from app.domains.profile.router import router as profile_router
from app.domains.reminders.router import router as reminders_router
from app.domains.training.router import router as training_router
from app.models import import_all_models

import_all_models()


@asynccontextmanager
async def lifespan(app: FastAPI):
    configure_logging("DEBUG" if get_settings().debug else "INFO")
    yield


def create_app() -> FastAPI:
    s = get_settings()
    app = FastAPI(
        title=s.app_name,
        version="1.0.0",
        lifespan=lifespan,
        docs_url="/api/docs",
        redoc_url="/api/redoc",
        openapi_url="/api/openapi.json",
    )
    app.add_middleware(RequestLogMiddleware)
    app.add_middleware(
        CORSMiddleware, allow_origins=s.cors_origins, allow_credentials=True, allow_methods=["*"], allow_headers=["*"]
    )
    register_error_handlers(app)

    api = APIRouter(prefix="/api")
    for r in (
        auth_router, profile_router, metrics_router, nutrition_router, meal_plans_router, budget_router,
        training_router, ai_router, analytics_router, reminders_router,
    ):
        api.include_router(r)

    @api.get("/health", tags=["meta"])
    async def health():
        return {"status": "ok", "ai_provider": s.ai_provider}

    app.include_router(api)
    return app


app = create_app()
