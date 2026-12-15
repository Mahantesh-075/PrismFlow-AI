import asyncio

from celery import Celery
from fastapi import HTTPException

from .core.config import settings as s
from .core.rate_limiter import redis_client
from .main import Generate, pipeline, setup

celery = Celery("studio", broker=s.redis_url, backend=s.redis_url)
celery.conf.update(
    result_expires=600, task_ignore_result=False, worker_prefetch_multiplier=1
)


async def execute(body, user):
    setup()
    redis = redis_client()
    try:
        return await pipeline(Generate(**body), user, redis)
    except HTTPException as e:
        return {"error": e.status_code, "detail": e.detail}
    finally:
        await redis.aclose()


@celery.task
def render(body, user):
    return asyncio.run(execute(body, user))
