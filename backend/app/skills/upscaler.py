import httpx
from fastapi import HTTPException
from starlette.concurrency import run_in_threadpool

from ..core.config import settings as s
from .image_ops import process


async def transform(data, size, remove=False):
    if size[0] * size[1] > 20_000_000:
        raise HTTPException(413, "4× exceeds 20 MP. Use a smaller source.")
    url = s.bg_remover_url if remove else s.upscaler_url
    if url and not s.offline:
        async with httpx.AsyncClient(timeout=25) as c:
            r = await c.post(url, content=data, headers={"Content-Type": "image/webp"})
            data = r.raise_for_status().content
            remove = False
    return await run_in_threadpool(process, data, size, "WEBP", remove)
