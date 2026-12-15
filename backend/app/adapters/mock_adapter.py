"""Seeded offline illustration. No external service or model."""

import hashlib
import math
import random
from io import BytesIO
from typing import ClassVar

from PIL import Image, ImageDraw
from starlette.concurrency import run_in_threadpool

from .base import BaseImageAdapter, UnifiedImageResponse


def landscape(req):
    rng = random.Random(hashlib.sha256(f"{req.prompt}|{req.seed}".encode()).digest())
    w, h = req.size
    img = Image.new("RGB", (w, h))
    d = ImageDraw.Draw(img)
    palettes = [
        ("#151037", "#9256bc", "#ff937c", "#fff2b1"),
        ("#061f3d", "#268995", "#ffb981", "#fff3cd"),
        ("#241444", "#6255b6", "#ff6e99", "#ffdfaa"),
    ]
    a, b, c, sun = rng.choice(palettes)

    def gradient(x, y, k):
        return tuple(
            int(int(x[i : i + 2], 16) * (1 - k) + int(y[i : i + 2], 16) * k)
            for i in (1, 3, 5)
        )

    for y in range(h):
        k = y / h
        d.line(
            (0, y, w, y),
            fill=gradient(a, b, k / 0.38)
            if k < 0.38
            else gradient(b, c, min(1, (k - 0.38) / 0.31)),
        )
    for i in range(230):
        x, y = rng.random() * w, rng.random() * 0.46 * h
        d.point((x, y), fill="white")
        if i % 32 == 0:
            d.line((x - 2, y, x + 2, y), fill=sun)
            d.line((x, y - 3, x, y + 3), fill=sun)
    x0 = w * rng.uniform(0.38, 0.65)
    y0 = 0.46 * h
    r = 0.185 * h
    d.ellipse((x0 - r, y0 - r, x0 + r, y0 + r), fill=sun)
    horizon = int(0.72 * h)
    for j in range(5):
        phase = rng.random() * 6
        points = [(0, horizon)]
        for x in range(w + 1):
            t = x / w
            y = (
                0.6
                + 0.045 * j
                - 0.29 * abs(t - 0.51)
                + 0.06 * math.sin(t * 9 + phase)
                + 0.025 * math.sin(t * 29 + phase)
                + 0.008 * math.sin(t * 94)
                + rng.uniform(-0.005, 0.005)
            ) * h
            points.append((x, min(y, horizon)))
        d.polygon(points + [(w, horizon)], fill=gradient(b, a, 0.18 + 0.2 * j))
    for y in range(horizon, h):
        k = (y - horizon) / (h - horizon)
        d.line((0, y, w, y), fill=gradient(c, a, k**0.54))
        for _ in range(6):
            x = rng.random() * w
            d.line((x, y, x + rng.random() * w * 0.09, y), fill=gradient(b, a, k))
        x = x0 + rng.uniform(-0.08, 0.08) * w
        d.line((x, y, x + rng.random() * w * 0.07, y), fill=gradient(sun, c, k))
    out = BytesIO()
    img.save(out, "WEBP", quality=94)
    return out.getvalue()


class MockAdapter(BaseImageAdapter):
    provider = "mock"
    models: ClassVar[dict[int, str]] = {
        1: "landscape-1",
        2: "landscape-2",
        3: "landscape-3",
    }

    async def generate(self, req, key):
        return UnifiedImageResponse(
            await run_in_threadpool(landscape, req),
            self.provider,
            self.models[req.tier],
        )
