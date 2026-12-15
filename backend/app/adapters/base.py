from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import ClassVar

import httpx
from pydantic import BaseModel, Field


class UnifiedImageRequest(BaseModel):
    prompt: str
    negative_prompt: str = ""
    tier: int = Field(ge=1, le=3)
    aspect_ratio: str = "1:1"
    seed: int = 0

    @property
    def size(self):
        n = {1: 768, 2: 1024, 3: 1344}[self.tier]
        ratios = {
            "1:1": (n, n),
            "16:9": (n, n * 9 // 16 // 8 * 8),
            "9:16": (n * 9 // 16 // 8 * 8, n),
            "4:3": (n, n * 3 // 4 // 8 * 8),
            "3:4": (n * 3 // 4 // 8 * 8, n),
        }
        return ratios.get(self.aspect_ratio, (n, n))


@dataclass
class UnifiedImageResponse:
    image: bytes
    provider: str
    model: str


class BaseImageAdapter(ABC):
    provider: str
    models: ClassVar[dict[int, str]]

    async def post(self, url, key, body):
        async with httpx.AsyncClient(timeout=25) as client:
            response = await client.post(
                url, headers={"Authorization": "Bearer " + key}, json=body
            )
            response.raise_for_status()
            return response

    @abstractmethod
    async def generate(
        self, req: UnifiedImageRequest, key: str
    ) -> UnifiedImageResponse: ...
