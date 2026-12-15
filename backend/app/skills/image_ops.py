from io import BytesIO

from fastapi import HTTPException
from PIL import Image, ImageChops, ImageOps


def process(data: bytes, size=None, fmt="WEBP", remove=False):
    with Image.open(BytesIO(data)) as src:
        if src.width * src.height > 20_000_000:
            raise HTTPException(413, "Image too large")
        img = ImageOps.exif_transpose(src).convert("RGBA")
    if size:
        img = ImageOps.fit(img, size, method=Image.Resampling.LANCZOS)
    if remove:
        # Flat-background approximation using the corner colour.
        pixel = img.getpixel((0, 0))
        assert isinstance(pixel, tuple)
        base = Image.new("RGB", img.size, pixel[:3])
        diff = ImageChops.difference(img.convert("RGB"), base).convert("L")
        img.putalpha(
            ImageChops.multiply(
                img.getchannel("A"),
                diff.point(lambda p: max(0, min(255, (p - 10) * 8))),
            )
        )
    if fmt == "JPEG":
        canvas = Image.new("RGB", img.size, "white")
        canvas.paste(img, mask=img.getchannel("A"))
        img = canvas
    buf = BytesIO()
    img.save(buf, fmt, quality=94)
    return buf.getvalue()
