import io

import numpy as np
from PIL import Image, ImageFilter, ImageEnhance

DISTORTIONS = {
    "blur": [0.8, 1.8, 3.5],
    "noise": [8, 20, 40],
    "dark": [0.75, 0.45, 0.20],
    "bright": [1.3, 1.8, 2.5],
    "jpeg": [65, 30, 10]
}

SCORES = [80, 60, 30]


def distort(image, kind, level, seed=42):
    image = image.convert("RGB")

    if kind == "original":
        return image.copy()

    value = DISTORTIONS[kind][level - 1]

    if kind == "blur":
        return image.filter(
            ImageFilter.GaussianBlur(value)
        )

    if kind == "noise":
        rng = np.random.default_rng(seed)
        array = np.asarray(image, dtype=np.float32)

        noise = rng.normal(
            0, value, array.shape
        )

        array = np.clip(
            array + noise, 0, 255
        ).astype(np.uint8)

        return Image.fromarray(array)

    if kind in ["dark", "bright"]:
        return ImageEnhance.Brightness(
            image
        ).enhance(value)

    if kind == "jpeg":
        buffer = io.BytesIO()

        image.save(
            buffer,
            format="JPEG",
            quality=value
        )

        buffer.seek(0)

        with Image.open(buffer) as result:
            return result.convert("RGB")

    raise ValueError(f"Unknown distortion: {kind}")
