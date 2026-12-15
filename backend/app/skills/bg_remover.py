from .upscaler import transform


async def remove_background(data, size):
    return await transform(data, size, True)
