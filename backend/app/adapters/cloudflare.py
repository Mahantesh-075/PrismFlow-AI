from base64 import b64decode
from typing import ClassVar

from ..core.config import settings as s
from .base import BaseImageAdapter, UnifiedImageResponse


class CloudflareAdapter(BaseImageAdapter):
    provider = "cloudflare"
    models: ClassVar[dict[int, str]] = {1: "@cf/black-forest-labs/flux-1-schnell"}

    async def generate(self, req, key):
        model = self.models[req.tier]
        r = await self.post(
            f"https://api.cloudflare.com/client/v4/accounts/{s.cloudflare_account_id}/ai/run/{model}",
            key,
            {"prompt": req.prompt, "steps": 4, "seed": req.seed},
        )
        return UnifiedImageResponse(
            b64decode(r.json()["result"]["image"]), self.provider, model
        )
