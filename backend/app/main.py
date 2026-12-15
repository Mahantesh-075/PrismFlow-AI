import json
import secrets
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Annotated, Literal

from fastapi import Depends, FastAPI, HTTPException, Request, Response
from fastapi import Path as Param
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field, SecretStr
from starlette.concurrency import run_in_threadpool

from .adapters.base import UnifiedImageRequest
from .adapters.mock_adapter import landscape
from .core import storage
from .core.config import settings as s
from .core.rate_limiter import credits_status, limited, redis_client
from .core.security import identity, master_key
from .engine import cache, router
from .engine.prompt_compiler import compile_prompt, guard
from .skills.bg_remover import remove_background
from .skills.image_ops import process
from .skills.upscaler import transform

templates = {
    p.stem: json.loads(p.read_text())
    for p in sorted(Path(__file__).with_name("templates").glob("*.json"))
}
templates["freeform"] = {
    "id": "freeform",
    "name": "Freeform",
    "base_prompt": "{subject}, {color_palette}, {title_text}",
    "negative_prompt": "blur, watermark",
    "default_tier": 1,
    "aspect_ratio": "1:1",
    "width": 1024,
    "height": 1024,
    "ui_variables": ["subject", "color_palette", "title_text"],
}


def setup():
    if s.auth_mode == "supabase" and not all(
        [s.supabase_url, s.supabase_anon_key, s.supabase_service_role_key, s.redis_url]
    ):
        raise RuntimeError("Hosted auth requires Supabase and Redis")
    if s.use_worker and not s.redis_url:
        raise RuntimeError("Workers require Redis")
    r2 = [
        s.r2_account_id,
        s.r2_access_key_id,
        s.r2_secret_access_key,
        s.r2_bucket_name,
        s.r2_public_url,
    ]
    if any(r2) and not all(r2):
        raise RuntimeError("Incomplete R2 settings")
    (s.data_dir / "images").mkdir(parents=True, exist_ok=True)
    master_key()


@asynccontextmanager
async def lifespan(app):
    setup()
    app.state.redis = redis_client()
    await app.state.redis.ping()
    yield
    await app.state.redis.aclose()


app = FastAPI(title="PrismFlow AI", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=[s.origin],
    allow_methods=["GET", "POST", "DELETE"],
    allow_headers=["Authorization", "Content-Type"],
)
api = "/api/v1"
User = Annotated[str, Depends(identity)]
Limited = Annotated[str, Depends(limited)]
Provider = Literal["google", "huggingface", "cloudflare", "together", "nvidia"]
ImageId = Annotated[str, Param(pattern="^[0-9a-f]{40}$")]


class VaultEntry(BaseModel):
    provider: Provider
    api_key: SecretStr = Field(min_length=6, max_length=4096)


class Generate(BaseModel):
    prompt: str = Field(min_length=1, max_length=1600, pattern=r"\S")
    request_id: str = Field(default="", pattern="^([0-9a-f-]{36})?$")
    template_id: str = "freeform"
    mode: Literal["draft", "standard", "master", "auto"] = "draft"
    seed: int = Field(default_factory=lambda: secrets.randbelow(2**31), ge=0, lt=2**31)
    smart_enhance: bool = True
    color_palette: str = Field("", max_length=120)
    title_text: str = Field("", max_length=120)


@app.exception_handler(RequestValidationError)
async def invalid(request, exc):
    return JSONResponse({"detail": "Invalid request fields"}, 422)


@app.get("/health")
async def health(request: Request):
    return {
        "status": "ok",
        "redis": bool(await request.app.state.redis.ping()),
        "offline": s.offline,
        "auth": s.auth_mode,
        "supabase": s.supabase_url if s.auth_mode == "supabase" else "",
        "anon": s.supabase_anon_key if s.auth_mode == "supabase" else "",
    }


@app.get(api + "/templates")
async def list_templates():
    return list(templates.values())


@app.get(api + "/sample")
async def sample():
    return Response(
        await run_in_threadpool(
            landscape,
            UnifiedImageRequest(
                prompt="Daybreak", tier=2, aspect_ratio="16:9", seed=26
            ),
        ),
        media_type="image/webp",
        headers={"Cache-Control": "public,max-age=86400"},
    )


@app.get(api + "/vault/keys")
async def vault(user: User):
    return list(await storage.records("GET", user, "key"))


@app.post(api + "/vault/keys")
async def save(entry: VaultEntry, user: Limited):
    key = entry.api_key.get_secret_value().strip()
    if len(key) < 6 or not key.isascii() or not key.isprintable():
        raise HTTPException(422, "Invalid key")
    await storage.save_key(user, entry.provider, key)
    return {"provider": entry.provider, "saved": True}


@app.delete(api + "/vault/keys/{provider}")
async def delete(provider: Provider, user: Limited):
    await storage.records("DELETE", user, "key", provider)
    return {"deleted": provider}


async def persist(user, data, info):
    uid = secrets.token_hex(20)
    url = await run_in_threadpool(storage.put, uid + ".webp", data)
    result = dict(info, id=uid, url=url)
    await storage.records("POST", user, "image", uid, result)
    return result


async def pipeline(body: Generate, user, redis):
    t = templates.get(body.template_id)
    if not t:
        raise HTTPException(400, "Unknown template")
    title = body.title_text.strip()
    text = t["base_prompt"].format(
        subject=body.prompt.strip(),
        color_palette=body.color_palette.strip() or "harmonious palette",
        title_text=("title text: " + title) if title else "clean composition",
    )
    negative_prompt = t["negative_prompt"]
    if not title and "text" not in negative_prompt:
        negative_prompt = negative_prompt + ", text, lettering"
    guard(text)
    personal = {} if s.offline else await storage.keys(user)
    community = router.pool()
    tier = {"draft": 1, "standard": 2, "master": 3}.get(body.mode)
    models = [
        (a.provider, a.models)
        for a in router.ADAPTERS
        if (not tier or tier in a.models)
        and (personal.get(a.provider) or community.get(a.provider))
    ]
    signature = json.dumps(
        [
            models,
            sorted(personal),
            s.offline,
            t,
            body.mode,
            body.smart_enhance,
            bool(s.groq_api_key),
            bool(s.google_ai_api_key),
        ],
        sort_keys=True,
    )
    key = f"render:{user}:" + cache.generate_cache_key(
        text, signature, t["aspect_ratio"], body.seed
    )
    if (hit := await cache.lookup(redis, key)) and await storage.records(
        "GET", user, "image", hit["id"]
    ):
        return dict(hit, cached=True)
    if body.request_id:
        await redis.set(f"status:{user}:{body.request_id}", "Compiling prompt", ex=30)
    compiled = await compile_prompt(
        text,
        negative_prompt,
        t["aspect_ratio"],
        body.smart_enhance,
        google_key=personal.get("google", ""),
    )
    req = UnifiedImageRequest(
        prompt=compiled.optimized_positive_prompt,
        negative_prompt=compiled.negative_prompt,
        tier=tier or compiled.tier,
        seed=body.seed,
        aspect_ratio=t["aspect_ratio"],
    )
    res, source = await router.route(
        req, redis, user, personal, community, request_id=body.request_id
    )
    if body.request_id:
        await redis.set(
            f"status:{user}:{body.request_id}",
            f"Tier {req.tier} · {res.provider} · Finishing",
            ex=30,
        )
    data = await run_in_threadpool(process, res.image, (t["width"], t["height"]))
    result = await persist(
        user,
        data,
        dict(
            body.model_dump(),
            tier=req.tier,
            provider=res.provider,
            model=res.model,
            source=source,
            width=t["width"],
            height=t["height"],
            compiled=req.prompt,
            cached=False,
        ),
    )
    await cache.store(redis, key, result)
    return result


@app.post(api + "/generate")
async def generate(body: Generate, user: Limited, request: Request):
    if s.use_worker:
        from .worker import render

        job = await run_in_threadpool(render.delay, body.model_dump(), user)
        result = await run_in_threadpool(job.get, timeout=240)
        if "error" in result:
            raise HTTPException(result["error"], result["detail"])
        return result
    return await pipeline(body, user, request.app.state.redis)


@app.get(api + "/status/{request_id}")
async def progress(
    request: Request,
    request_id: Annotated[str, Param(pattern="^[0-9a-f-]{36}$")],
    user: User,
):
    return {"stage": await request.app.state.redis.get(f"status:{user}:{request_id}")}


@app.get(api + "/credits")
async def credits(request: Request, user: User):
    status = await credits_status(request.app.state.redis, user)
    personal = await storage.records("GET", user, "key")
    pool_providers = [
        p
        for p, k in router.pool().items()
        if k and (p != "cloudflare" or s.cloudflare_account_id)
    ]
    return {
        **status,
        "pool_providers": pool_providers,
        "personal_providers": list(personal),
        "offline": s.offline,
    }


@app.get(api + "/gallery")
async def gallery(user: User):
    return list((await storage.records("GET", user, "image")).values())


@app.delete(api + "/gallery/{uid}")
async def delete_gallery_item(uid: ImageId, user: Limited):
    found = await storage.records("GET", user, "image", uid)
    if not found.get(uid):
        raise HTTPException(404)
    await storage.records("DELETE", user, "image", uid)
    await run_in_threadpool(storage.remove, uid + ".webp")
    return {"deleted": uid}


@app.get(api + "/images/{uid}.webp")
async def image(uid: ImageId):
    # Random 160-bit share link, same access model as public R2.
    file = s.data_dir / "images" / (uid + ".webp")
    if not file.is_file():
        raise HTTPException(404)
    return Response(await run_in_threadpool(file.read_bytes), media_type="image/webp")


async def original(user, uid):
    item = (await storage.records("GET", user, "image", uid)).get(uid)
    if not item:
        raise HTTPException(404)
    return item, await run_in_threadpool(storage.fetch, uid + ".webp")


@app.post(api + "/skills/{uid}/{skill}")
async def skill_action(
    uid: ImageId, skill: Literal["upscale", "remove-bg"], user: Limited
):
    item, data = await original(user, uid)
    factor = 4 if skill == "upscale" else 1
    size = item["width"] * factor, item["height"] * factor
    edited = (
        await transform(data, size)
        if factor == 4
        else await remove_background(data, size)
    )
    return await persist(
        user,
        edited,
        dict(item, width=size[0], height=size[1], skill=skill, cached=False),
    )


@app.get(api + "/export/{uid}")
async def export(
    uid: ImageId, user: Limited, fmt: Literal["png", "webp", "jpeg"] = "webp"
):
    _, data = await original(user, uid)
    if fmt != "webp":
        data = await run_in_threadpool(process, data, None, fmt.upper())
    return Response(data, media_type="image/" + fmt)
