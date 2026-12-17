import re
import warnings

from io import BytesIO

from PIL import Image


MAX_FILE_SIZE = 20 * 1024 * 1024

MAX_PIXELS = 25_000_000

MEDIA_TYPES = {
    "JPEG": "image/jpeg",
    "PNG": "image/png",
    "WEBP": "image/webp"
}


def normalize_hash(value):

    if not re.fullmatch(
        r"0x[0-9a-fA-F]{64}",
        value
    ):
        raise ValueError("Invalid SHA-256 hash")

    return value.lower()


def validate_image(content):

    if not content:
        raise ValueError("Empty image")

    if len(content) > MAX_FILE_SIZE:
        raise ValueError("Image exceeds 20 MB")

    try:

        with warnings.catch_warnings():

            warnings.simplefilter(
                "error",
                Image.DecompressionBombWarning
            )

            with Image.open(BytesIO(content)) as image:

                image_format = image.format

                width, height = image.size

                if image_format not in MEDIA_TYPES:
                    raise ValueError("Unsupported image format")

                if width * height > MAX_PIXELS:
                    raise ValueError("Image exceeds pixel limit")

                image.verify()

            with Image.open(BytesIO(content)) as image:
                image.load()

    except ValueError:
        raise

    except Exception as error:
        raise ValueError(
            "Invalid or corrupted image"
        ) from error

    return {
        "format": image_format,
        "width": width,
        "height": height,
        "mediaType": MEDIA_TYPES[image_format]
    }
