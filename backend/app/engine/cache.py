import hashlib
import json


def generate_cache_key(prompt: str, model_id: str, aspect_ratio: str, seed: int) -> str:
    normalized = " ".join(prompt.split())
    return hashlib.sha256(
        json.dumps(
            [normalized, model_id, aspect_ratio, seed], ensure_ascii=False
        ).encode()
    ).hexdigest()


async def lookup(redis, key):
    value = await redis.get(key)
    return json.loads(value) if value else None


async def store(redis, key, result):
    await redis.set(key, json.dumps(result), ex=86400)
