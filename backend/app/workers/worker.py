"""ARQ worker. Run with:  arq app.workers.worker.WorkerSettings"""

from arq.connections import RedisSettings

from app.core.config import get_settings
from app.core.logging import configure_logging
from app.domains.ai.jobs import run_job
from app.models import import_all_models

import_all_models()


async def run_job_task(ctx, job_id: int) -> None:
    await run_job(job_id)


async def startup(ctx) -> None:
    configure_logging()


class WorkerSettings:
    functions = [run_job_task]
    on_startup = startup
    redis_settings = RedisSettings.from_dsn(get_settings().redis_url)
    max_jobs = 5
    job_timeout = 180
