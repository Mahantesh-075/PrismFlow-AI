from base64 import b64decode
from typing import ClassVar

from .base import BaseImageAdapter, UnifiedImageResponse


class TogetherAdapter(BaseImageAdapter):
    provider = "together"
    models: ClassVar[dict[int, str]] = {
        2: "black-forest-labs/FLUX.1-dev",
        3: "black-forest-labs/FLUX.1-dev",
    }

    async def generate(self, req, key):
        model = self.models[req.tier]
        w, h = req.size
        r = await self.post(
            "https://api.together.xyz/v1/images/generations",
            key,
            {
                "model": model,
                "prompt": req.prompt,
                "width": w,
                "height": h,
                "steps": 24 if req.tier == 2 else 30,
                "seed": req.seed,
                "response_format": "b64_json",
                "n": 1,
            },
        )
        return UnifiedImageResponse(
            b64decode(r.json()["data"][0]["b64_json"]), self.provider, model
        )
