import numpy as np
from PIL import Image, ImageOps

IMAGE_SIZE = 128


def load_image(path):
    with Image.open(path) as image:
        return ImageOps.exif_transpose(image).convert("RGB")


def extract_features(image):
    image = image.convert("RGB").resize(
        (IMAGE_SIZE, IMAGE_SIZE),
        Image.Resampling.BILINEAR
    )

    rgb = np.asarray(image, dtype=np.float32) / 255.0
    hsv = np.asarray(image.convert("HSV"), dtype=np.float32) / 255.0
    gray = np.asarray(image.convert("L"), dtype=np.float32) / 255.0

    features = {}

    for space, array in [("rgb", rgb), ("hsv", hsv)]:
        for channel in range(3):
            values = array[:, :, channel]

            features[f"{space}_{channel}_mean"] = float(values.mean())
            features[f"{space}_{channel}_std"] = float(values.std())

            hist, _ = np.histogram(
                values, bins=16, range=(0, 1)
            )
            hist = hist / values.size

            for index, value in enumerate(hist):
                features[f"{space}_{channel}_hist_{index}"] = float(value)

    features["brightness"] = float(gray.mean())
    features["contrast"] = float(gray.std())
    features["dark_fraction"] = float((gray < 0.1).mean())
    features["bright_fraction"] = float((gray > 0.9).mean())

    gy, gx = np.gradient(gray)
    magnitude = np.sqrt(gx ** 2 + gy ** 2)

    features["gradient_mean"] = float(magnitude.mean())
    features["gradient_std"] = float(magnitude.std())
    features["edge_density"] = float((magnitude > 0.08).mean())

    laplacian = (
        gray[:-2, 1:-1]
        + gray[2:, 1:-1]
        + gray[1:-1, :-2]
        + gray[1:-1, 2:]
        - 4 * gray[1:-1, 1:-1]
    )

    features["sharpness"] = float(laplacian.var())

    angles = np.mod(np.arctan2(gy, gx), np.pi)

    hist, _ = np.histogram(
        angles,
        bins=9,
        range=(0, np.pi),
        weights=magnitude
    )

    hist = hist / max(float(hist.sum()), 1e-8)

    for index, value in enumerate(hist):
        features[f"gradient_orientation_{index}"] = float(value)

    for row in range(4):
        for col in range(4):
            block = gray[
                row * 32:(row + 1) * 32,
                col * 32:(col + 1) * 32
            ]

            features[f"block_{row}_{col}_mean"] = float(block.mean())
            features[f"block_{row}_{col}_std"] = float(block.std())

    return features
