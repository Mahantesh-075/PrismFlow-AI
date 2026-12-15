from typing import ClassVar

from .base import BaseImageAdapter, UnifiedImageResponse


class HuggingFaceAdapter(BaseImageAdapter):
    provider = "huggingface"
    models: ClassVar[dict[int, str]] = {
        1: "black-forest-labs/FLUX.1-schnell",
        2: "stabilityai/stable-diffusion-xl-base-1.0",
    }

    async def generate(self, req, key):
        model = self.models[req.tier]
        w, h = req.size
        params = {
            "seed": req.seed,
            "width": w,
            "height": h,
            "num_inference_steps": 4 if req.tier == 1 else 24,
        }
        if req.tier == 2:
            params["negative_prompt"] = req.negative_prompt
        r = await self.post(
            "https://router.huggingface.co/hf-inference/models/" + model,
            key,
            {"inputs": req.prompt, "parameters": params},
        )
        return UnifiedImageResponse(r.content, self.provider, model)
