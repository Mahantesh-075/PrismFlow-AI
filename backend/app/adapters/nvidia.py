from base64 import b64decode
from typing import ClassVar

from .base import BaseImageAdapter, UnifiedImageResponse


class NvidiaAdapter(BaseImageAdapter):
    provider = "nvidia"
    models: ClassVar[dict[int, str]] = {2: "stabilityai/stable-diffusion-xl"}

    async def generate(self, req, key):
        model = self.models[2]
        r = await self.post(
            "https://ai.api.nvidia.com/v1/genai/" + model,
            key,
            {
                "text_prompts": [
                    {"text": req.prompt, "weight": 1},
                    {"text": req.negative_prompt, "weight": -1},
                ],
                "steps": 24,
                "seed": req.seed,
                "width": 1024,
                "height": 1024,
            },
        )
        return UnifiedImageResponse(
            b64decode(r.json()["artifacts"][0]["base64"]), self.provider, model
        )
