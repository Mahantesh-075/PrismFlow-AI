"""Google Gemini native image generation adapter (replaces retired Imagen API)."""

from base64 import b64decode
from typing import ClassVar

import httpx

from .base import BaseImageAdapter, UnifiedImageResponse

GEMINI_IMAGE_FALLBACKS = (
    "gemini-2.5-flash-image",
    "gemini-3.1-flash-image-preview",
    "gemini-3.1-flash-image",
    "gemini-nano-banana-3",
    "gemini-3-pro-image-preview",
    "gemini-2.0-flash-exp-image-generation",
)


class GoogleImagenAdapter(BaseImageAdapter):
    provider = "google"
    models: ClassVar[dict[int, str]] = {
        1: "gemini-2.5-flash-image",
        2: "gemini-3.1-flash-image-preview",
        3: "gemini-nano-banana-3",
    }

    async def generate(self, req, key):
        primary = self.models[req.tier]
        candidates = [primary, *(m for m in GEMINI_IMAGE_FALLBACKS if m != primary)]
        last_error: httpx.HTTPStatusError | None = None
        async with httpx.AsyncClient(timeout=25) as client:
            for model in candidates:
                response = await client.post(
                    f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
                    headers={"x-goog-api-key": key},
                    json={
                        "contents": [{"parts": [{"text": req.prompt}]}],
                        "generationConfig": {
                            "responseModalities": ["IMAGE"],
                            "imageConfig": {"aspectRatio": req.aspect_ratio},
                        },
                    },
                )
                if response.status_code == 404 or (
                    response.status_code == 429 and "limit: 0" in response.text
                ):
                    try:
                        response.raise_for_status()
                    except httpx.HTTPStatusError as exc:
                        last_error = exc
                        continue
                response.raise_for_status()
                for part in response.json()["candidates"][0]["content"]["parts"]:
                    if "inlineData" in part:
                        return UnifiedImageResponse(
                            b64decode(part["inlineData"]["data"]),
                            self.provider,
                            model,
                        )
                raise ValueError("No image returned")
        if last_error is not None:
            raise last_error
        raise ValueError("No image returned")
