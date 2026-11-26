from __future__ import annotations

import logging
from typing import Any

from .config import (
    REDIS_URL,
    REPORT_JOB_MAX_TRIES,
    REPORT_JOB_TIMEOUT_SECONDS,
    REPORT_QUEUE_ENABLED,
    REPORT_QUEUE_NAME,
    REPORT_WORKER_MAX_JOBS,
)
from .report_service import generate_and_store_report

logger = logging.getLogger(__name__)

_redis_pool: Any | None = None


def report_queue_enabled() -> bool:
    return REPORT_QUEUE_ENABLED


async def _get_redis_pool() -> Any:
    global _redis_pool
    if _redis_pool is not None:
        return _redis_pool
    if not REDIS_URL:
        raise RuntimeError("REPORT_QUEUE_ENABLED=true 时必须配置 REDIS_URL")
    from arq.connections import RedisSettings, create_pool

    _redis_pool = await create_pool(RedisSettings.from_dsn(REDIS_URL))
    return _redis_pool


async def enqueue_report(assessment_id: str) -> str | None:
    """把报告任务放入 Redis 队列；同一 assessment_id 只允许一个 job。"""
    pool = await _get_redis_pool()
    job = await pool.enqueue_job(
        "generate_report_task",
        assessment_id,
        _job_id=f"report:{assessment_id}",
        _queue_name=REPORT_QUEUE_NAME,
    )
    if job is None:
        logger.info("报告任务已存在，跳过重复入队 assessment_id=%s", assessment_id)
        return None
    return job.job_id


async def generate_report_task(ctx: dict[str, Any], assessment_id: str) -> bool:
    attempt = int(ctx.get("job_try") or 1)
    max_tries = int(ctx.get("max_tries") or REPORT_JOB_MAX_TRIES)
    return await generate_and_store_report(
        assessment_id,
        attempt=attempt,
        max_tries=max_tries,
    )


def build_worker_settings() -> type:
    """构造 arq WorkerSettings；仅 Worker 进程导入 arq，Web 进程可保持轻量。"""
    from arq.connections import RedisSettings

    if not REDIS_URL:
        raise RuntimeError("Worker 启动失败：必须配置 REDIS_URL")

    class WorkerSettings:
        functions = [generate_report_task]
        redis_settings = RedisSettings.from_dsn(REDIS_URL)
        queue_name = REPORT_QUEUE_NAME
        max_jobs = REPORT_WORKER_MAX_JOBS
        job_timeout = REPORT_JOB_TIMEOUT_SECONDS
        max_tries = REPORT_JOB_MAX_TRIES
        keep_result = 3600
        retry_jobs = True

    return WorkerSettings
