import asyncio

import httpx
from fastapi import HTTPException

from ..adapters.base import BaseImageAdapter
from ..adapters.cloudflare import CloudflareAdapter
from ..adapters.google_imagen import GoogleImagenAdapter
from ..adapters.huggingface import HuggingFaceAdapter
from ..adapters.mock_adapter import MockAdapter
from ..adapters.nvidia import NvidiaAdapter
from ..adapters.together_ai import TogetherAdapter
from ..core.config import settings as s
from ..core.rate_limiter import reserve

ADAPTERS: list[BaseImageAdapter] = [
    CloudflareAdapter(),
    HuggingFaceAdapter(),
    GoogleImagenAdapter(),
    TogetherAdapter(),
    NvidiaAdapter(),
]


def pool():
    return {
        "cloudflare": s.cloudflare_api_token,
        "huggingface": s.hf_token,
        "google": s.google_ai_api_key,
        "together": s.together_api_key,
        "nvidia": s.nvidia_nim_api_key,
    }


def _error_summary(response: httpx.Response) -> str:
    try:
        err = response.json().get("error", {})
        msg = err.get("message") if isinstance(err, dict) else ""
    except ValueError:
        msg = ""
    if not msg:
        return f"HTTP {response.status_code}"
    clean = " ".join(str(msg).split())
    return clean[:180] + ("..." if len(clean) > 180 else "")


async def route(req, redis, user, personal, community, adapters=None, request_id=""):
    if adapters is None and (
        s.offline or not any([*personal.values(), *community.values()])
    ):
        return await MockAdapter().generate(req, ""), "offline"
    charged = False
    attempts: list[str] = []
    for source, keys in (("personal", personal), ("community", community)):
        for adapter in ADAPTERS if adapters is None else adapters:
            provider = adapter.provider
            if req.tier not in adapter.models or not keys.get(provider):
                continue
            if (
                provider == "cloudflare"
                and not s.cloudflare_account_id
                and adapters is None
            ):
                continue
            cooldown = f"cooldown:{provider}" + (
                ":" + user if source == "personal" else ""
            )
            if await redis.exists(cooldown):
                ttl = await redis.ttl(cooldown)
                attempts.append(f"{provider} cooldown {max(0, ttl)}s")
                continue
            if source == "community" and not charged:
                if not await reserve(redis, user):
                    raise HTTPException(429, "Community credits exhausted for today")
                charged = True
            if request_id:
                await redis.set(
                    f"status:{user}:{request_id}",
                    f"Tier {req.tier} · {provider}",
                    ex=30,
                )
            try:
                async with asyncio.timeout(25):
                    return await adapter.generate(req, keys[provider]), source
            except httpx.HTTPStatusError as e:
                code = e.response.status_code
                attempts.append(f"{provider} ({code}): {_error_summary(e.response)}")
                if code in (401, 403, 404):
                    continue
                if code != 429 and code < 500:
                    if (
                        "API_KEY_INVALID" in e.response.text
                        or "API key" in e.response.text
                    ):
                        raise HTTPException(
                            400, "Invalid API key. Check your key in the Vault."
                        ) from None
                    raise HTTPException(400, "Provider rejected the request") from None
            except (TimeoutError, httpx.TransportError):
                attempts.append(f"{provider}: timeout or network error")
            except (KeyError, IndexError, ValueError):
                raise HTTPException(502, "Provider returned no usable image") from None
            await redis.set(cooldown, "1", ex=60)
    detail = (
        f"No available provider for this tier ({'; '.join(attempts)})."
        if attempts
        else "No available provider for this tier. Check credentials or retry shortly."
    )
    raise HTTPException(503, detail)
