"""Background jobs. Preferred path: ARQ worker via Redis. If Redis is down, the job runs in
FastAPI's BackgroundTasks so the feature still works (just in-process)."""

import logging

from arq import create_pool
from arq.connections import RedisSettings
from fastapi import BackgroundTasks
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.db import SessionLocal
from app.core.errors import AppError, NotFound
from app.domains.ai.models import AiJob

log = logging.getLogger(__name__)


def job_out(job: AiJob) -> dict:
    return {"id": job.id, "kind": job.kind, "status": job.status, "result": job.result, "error": job.error}


async def run_job(job_id: int) -> None:
    from app.domains.nutrition.plans_service import generate
    from app.domains.profile.service import get_profile

    async with SessionLocal() as db:
        job = await db.get(AiJob, job_id)
        if job is None or job.status not in ("queued", "running"):
            return
        job.status = "running"
        await db.commit()
        try:
            if job.kind == "meal_plan":
                profile = await get_profile(db, job.user_id)
                plan = await generate(db, profile, job.input.get("kind", "daily"), job.input.get("use_ai", True))
                job.result = {"meal_plan_id": plan.id, "source": plan.source}
            else:
                raise AppError(f"Unknown job kind {job.kind}")
            job.status = "done"
        except AppError as e:
            job.status, job.error = "failed", e.message
        except Exception:  # noqa: BLE001
            log.exception("job %s failed", job_id)
            job.status, job.error = "failed", "Something went wrong while generating. Please try again."
        await db.commit()


async def enqueue_job(db: AsyncSession, background: BackgroundTasks, user_id: int, kind: str, payload: dict) -> AiJob:
    job = AiJob(user_id=user_id, kind=kind, status="queued", input=payload)
    db.add(job)
    await db.commit()
    await db.refresh(job)

    needs_ai = payload.get("use_ai") and get_settings().ai_provider != "mock"
    if not needs_ai:  # rule-based generation takes milliseconds: do it now
        await run_job(job.id)
        await db.refresh(job)
        return job
    try:
        pool = await create_pool(RedisSettings.from_dsn(get_settings().redis_url))
        await pool.enqueue_job("run_job_task", job.id)
        await pool.aclose()
    except Exception:  # noqa: BLE001
        log.warning("redis unavailable, running job %s in-process", job.id)
        background.add_task(run_job, job.id)
    return job


async def get_job(db: AsyncSession, user_id: int, job_id: int) -> AiJob:
    job = await db.get(AiJob, job_id)
    if job is None or job.user_id != user_id:
        raise NotFound("Job")
    return job
