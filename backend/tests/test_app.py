from io import BytesIO
from typing import ClassVar

import httpx
import pytest
from cryptography.exceptions import InvalidTag
from fastapi.testclient import TestClient
from PIL import Image

from app.adapters.base import UnifiedImageRequest, UnifiedImageResponse
from app.core.config import settings as s
from app.core.rate_limiter import redis_client
from app.core.security import decrypt_api_key, encrypt_api_key, master_key
from app.engine.cache import generate_cache_key
from app.engine.router import route
from app.main import app


@pytest.fixture(autouse=True)
def isolated(tmp_path, monkeypatch):
    for k, v in {
        "data_dir": tmp_path,
        "auth_mode": "local",
        "redis_url": "",
        "offline": True,
        "byok_encryption_master_key": "",
        "r2_public_url": "",
        "r2_account_id": "",
        "r2_access_key_id": "",
        "r2_secret_access_key": "",
        "r2_bucket_name": "",
        "rate_per_minute": 20,
        "pool_daily_limit": 2,
        "use_worker": False,
    }.items():
        monkeypatch.setattr(s, k, v)
    master_key.cache_clear()
    yield
    master_key.cache_clear()


def test_cipher():
    cipher = encrypt_api_key("provider-key", "alice")
    assert len(master_key()) == 32 and cipher != encrypt_api_key(
        "provider-key", "alice"
    )
    assert decrypt_api_key(cipher, "alice") == "provider-key"
    with pytest.raises(InvalidTag):
        decrypt_api_key(cipher, "bob")


class Adapter:
    models: ClassVar[dict[int, str]] = {1: "x"}

    def __init__(self, provider):
        self.provider = provider

    async def generate(self, req, key):
        if key == "timeout":
            raise TimeoutError
        if key in ("429", "503"):
            response = httpx.Response(
                int(key), request=httpx.Request("POST", "https://example.org")
            )
            response.raise_for_status()
        return UnifiedImageResponse(b"image", self.provider, "x")


@pytest.mark.parametrize("err", ["429", "503", "timeout"])
async def test_failover(err):
    redis = redis_client()
    adapters = [Adapter("a"), Adapter("b")]
    req = UnifiedImageRequest(tier=1, prompt="moon")
    result, source = await route(
        req, redis, "owner", {}, {"a": err, "b": "ok"}, adapters
    )
    assert result.provider == "b" and source == "community"
    assert 0 < await redis.ttl("cooldown:a") <= 60
    await redis.aclose()


async def test_byok_first():
    redis = redis_client()
    ad = [Adapter("a"), Adapter("b")]
    req = UnifiedImageRequest(tier=1, prompt="example")
    res, source = await route(req, redis, "u", {"b": "key"}, {"a": "pool"}, ad)
    assert (res.provider, source) == ("b", "personal")
    res, source = await route(req, redis, "u", {"a": "429"}, {"a": "pool"}, ad)
    assert source == "community" and await redis.exists("cooldown:a:u")
    await redis.aclose()


headers = {"Authorization": "Bearer " + "a" * 48}
other = {"Authorization": "Bearer " + "b" * 48}


def test_vault():
    with TestClient(app) as c:
        url = "/api/v1/vault/keys"
        assert c.get(url).status_code == 401
        value = "never-show-this-value"
        body = {"provider": "google", "api_key": value}
        r = c.post(url, json=body, headers=headers)
        assert r.status_code == 200 and value not in r.text
        assert value.encode() not in (s.data_dir / "studio.db").read_bytes()
        assert c.get(url, headers=headers).json() == ["google"]
        assert c.get(url, headers=other).json() == []
        assert c.delete(url + "/google", headers=headers).is_success
        assert not c.get(url, headers=headers).json()


def test_full_pipeline():
    with TestClient(app, headers=headers) as c:
        url = "/api/v1/generate"
        body = {
            "prompt": "Dawn",
            "template_id": "youtube_thumbnail",
            "seed": 1,
            "title_text": "FIRE",
        }
        r = c.post(url, json=body)
        assert r.status_code == 200, r.text
        info = r.json()
        assert (
            info["provider"] == "mock"
            and "thumbnail" in info["compiled"]
            and "FIRE" in info["compiled"]
        )
        img = Image.open(BytesIO(c.get(info["url"]).content))
        assert img.format == "WEBP" and img.size == (1280, 720)
        assert c.post(url, json=body).json()["cached"]
        assert c.post(url, json={**body, "mode": "master"}).json()["tier"] == 3
        assert c.get("/api/v1/gallery", headers=other).json() == []
        assert c.post("/api/v1/skills/" + info["id"] + "/remove-bg").is_success
        assert c.get("/api/v1/export/" + info["id"] + "?fmt=png").content.startswith(
            b"\x89PNG"
        )
        assert (
            c.post(url, json={"prompt": "nsfw", "smart_enhance": False}).status_code
            == 400
        )


def test_limit():
    s.rate_per_minute = 1
    with TestClient(app, headers=headers) as c:
        url = "/api/v1/generate"
        assert c.post(url, json={"prompt": "nsfw"}).status_code == 400
        assert c.post(url, json={"prompt": "nsfw"}).status_code == 429


def test_hash():
    assert generate_cache_key("a  b", "m", "1:1", 0) == generate_cache_key(
        "a b", "m", "1:1", 0
    )


async def test_daily_quota():
    from fastapi import HTTPException

    redis = redis_client()
    req = UnifiedImageRequest(prompt="lake", tier=1)
    for _ in range(2):
        await route(req, redis, "owner", {}, {"a": "key"}, [Adapter("a")])
    with pytest.raises(HTTPException) as err:
        await route(req, redis, "owner", {}, {"a": "key"}, [Adapter("a")])
    assert err.value.status_code == 429
    _, source = await route(req, redis, "owner", {"a": "key"}, {}, [Adapter("a")])
    assert source == "personal"
    await redis.aclose()


async def test_google_adapter(monkeypatch):
    from app.adapters.google_imagen import GoogleImagenAdapter

    async def post(self, url, headers, json):
        assert url.endswith(":generateContent")
        assert headers["x-goog-api-key"] == "test"
        return httpx.Response(
            200,
            request=httpx.Request("POST", url),
            json={
                "candidates": [
                    {"content": {"parts": [{"inlineData": {"data": "YWJj"}}]}}
                ]
            },
        )

    monkeypatch.setattr(httpx.AsyncClient, "post", post)
    result = await GoogleImagenAdapter().generate(
        UnifiedImageRequest(prompt="moon", tier=3), "test"
    )
    assert result.image == b"abc"


async def test_google_adapter_tier1_and_404_fallback(monkeypatch):
    from app.adapters.google_imagen import GoogleImagenAdapter

    seen: list[str] = []

    async def post(self, url, headers, json):
        seen.append(url)
        if "gemini-2.5-flash-image" in url:
            return httpx.Response(404, request=httpx.Request("POST", url))
        return httpx.Response(
            200,
            request=httpx.Request("POST", url),
            json={
                "candidates": [
                    {"content": {"parts": [{"inlineData": {"data": "YWJj"}}]}}
                ]
            },
        )

    monkeypatch.setattr(httpx.AsyncClient, "post", post)
    result = await GoogleImagenAdapter().generate(
        UnifiedImageRequest(prompt="moon", tier=1), "test"
    )
    assert result.image == b"abc"
    assert result.model == "gemini-3.1-flash-image-preview"
    assert len(seen) == 2


async def test_personal_google_prompt_compiler(monkeypatch):
    from app.engine.prompt_compiler import compile_prompt

    monkeypatch.setattr(s, "offline", False)
    monkeypatch.setattr(s, "groq_api_key", "")
    monkeypatch.setattr(s, "google_ai_api_key", "")

    async def post(self, url, headers, json):
        assert headers["x-goog-api-key"] == "personal-gemini-key"
        return httpx.Response(
            200,
            request=httpx.Request("POST", url),
            json={
                "candidates": [
                    {
                        "content": {
                            "parts": [
                                {
                                    "text": '{"safe": true, "optimized_positive_prompt": "luminous canyon at dawn", "negative_prompt": "blur", "recommended_aspect_ratio": "16:9", "tier": 2}'
                                }
                            ]
                        }
                    }
                ]
            },
        )

    monkeypatch.setattr(httpx.AsyncClient, "post", post)
    compiled = await compile_prompt(
        "canyon at dawn", "blur", "16:9", True, google_key="personal-gemini-key"
    )
    assert compiled.optimized_positive_prompt == "luminous canyon at dawn"
    assert compiled.tier == 2


def test_album_and_status():
    with TestClient(app, headers=headers) as c:
        ident = "a" * 36
        r = c.post(
            "/api/v1/generate",
            json={
                "prompt": "floral",
                "request_id": ident,
                "template_id": "album_cover_3000",
                "mode": "auto",
            },
        )
        assert r.is_success
        assert r.json()["tier"] == 1
        assert Image.open(BytesIO(c.get(r.json()["url"]).content)).size == (3000, 3000)
        assert "mock" in c.get("/api/v1/status/" + ident).json()["stage"]
        assert c.get("/api/v1/status/" + ident, headers=other).json()["stage"] is None


def test_auto_tier_and_gallery_delete_and_credits():
    with TestClient(app, headers=headers) as c:
        credits_res = c.get("/api/v1/credits")
        assert credits_res.status_code == 200
        assert credits_res.json()["limit"] == 2
        assert credits_res.json()["remaining"] == 2

        simple = c.post(
            "/api/v1/generate",
            json={"prompt": "sunset lake", "template_id": "freeform", "mode": "auto", "seed": 7},
        ).json()
        assert simple["tier"] == 1

        titled = c.post(
            "/api/v1/generate",
            json={
                "prompt": "sunset lake",
                "template_id": "freeform",
                "mode": "auto",
                "title_text": "DAWN",
                "seed": 8,
            },
        ).json()
        assert titled["tier"] == 3

        assert c.delete("/api/v1/gallery/" + simple["id"], headers=other).status_code == 404
        assert c.delete("/api/v1/gallery/" + simple["id"]).is_success
        assert c.get(simple["url"]).status_code == 404

        regenerated = c.post(
            "/api/v1/generate",
            json={"prompt": "sunset lake", "template_id": "freeform", "mode": "auto", "seed": 7},
        ).json()
        assert not regenerated["cached"]
        assert c.get(regenerated["url"]).status_code == 200


async def test_prompt_compiler_normalization(monkeypatch):
    from app.engine.prompt_compiler import compile_prompt

    monkeypatch.setattr(s, "offline", False)
    monkeypatch.setattr(s, "groq_api_key", "test-groq-key")

    async def post(self, url, headers, json):
        return httpx.Response(
            200,
            request=httpx.Request("POST", url),
            json={
                "choices": [
                    {
                        "message": {
                            "content": '{"safe": true, "optimized_positive_prompt": "sunlit mountain lake", "negative_prompt": "blur", "recommended_aspect_ratio": "21:9", "tier": "5"}'
                        }
                    }
                ]
            },
        )

    monkeypatch.setattr(httpx.AsyncClient, "post", post)
    compiled = await compile_prompt("mountain lake", "blur", "16:9", True)
    assert compiled.recommended_aspect_ratio == "16:9"
    assert compiled.tier == 3


def test_aspect_ratios():
    assert UnifiedImageRequest(prompt="a", tier=2, aspect_ratio="16:9").size == (1024, 576)
    assert UnifiedImageRequest(prompt="a", tier=2, aspect_ratio="9:16").size == (576, 1024)
    assert UnifiedImageRequest(prompt="a", tier=2, aspect_ratio="4:3").size == (1024, 768)
    assert UnifiedImageRequest(prompt="a", tier=2, aspect_ratio="3:4").size == (768, 1024)
