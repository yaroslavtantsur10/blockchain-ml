from fastapi import (
    APIRouter,
    File,
    HTTPException,
    UploadFile,
    Response
)

from api.config import DB_PATH

from api.validation import (
    MAX_FILE_SIZE,
    normalize_hash,
    validate_image
)

from storage.image_storage import ImageStorage


router = APIRouter(
    prefix="/api/images",
    tags=["Images"]
)


def get_storage():

    return ImageStorage(DB_PATH)


def checked_hash(value):

    try:
        return normalize_hash(value)

    except ValueError as error:
        raise HTTPException(
            status_code=400,
            detail=str(error)
        ) from error


@router.post("", status_code=201)
def upload_image(file: UploadFile = File(...)):

    try:

        content = file.file.read(MAX_FILE_SIZE + 1)

    finally:

        file.file.close()

    if len(content) > MAX_FILE_SIZE:

        raise HTTPException(
            status_code=413,
            detail="Image exceeds 20 MB"
        )

    try:

        info = validate_image(content)

    except ValueError as error:

        raise HTTPException(
            status_code=400,
            detail=str(error)
        ) from error

    filename = (
        (file.filename or "image")
        .replace("\\", "/")
        .split("/")[-1]
    )[:255] or "image"

    storage = get_storage()

    image_hash = storage.save_bytes(
        content,
        filename
    )

    integrity = storage.verify_integrity(image_hash)

    if not integrity["valid"]:

        raise HTTPException(
            status_code=409,
            detail="Stored image integrity mismatch"
        )

    metadata = storage.get_metadata(image_hash)

    return {
        "imageHash": image_hash,
        "filename": metadata["filename"],
        "sizeBytes": metadata["size_bytes"],
        "createdAt": metadata["created_at"],
        "imageUrl": "/api/images/" + image_hash,
        "integrityValid": True,
        **info
    }


@router.get("/{image_hash}")
def download_image(image_hash: str):

    image_hash = checked_hash(image_hash)

    storage = get_storage()

    try:

        content = storage.get_image(image_hash)

    except KeyError:

        raise HTTPException(
            status_code=404,
            detail="Image not found"
        )

    if storage.calculate_hash(content) != image_hash:

        raise HTTPException(
            status_code=409,
            detail="Image integrity mismatch"
        )

    try:

        info = validate_image(content)

    except ValueError as error:

        raise HTTPException(
            status_code=409,
            detail=str(error)
        ) from error

    return Response(
        content=content,
        media_type=info["mediaType"],
        headers={
            "X-Image-Hash": image_hash,
            "X-Content-Type-Options": "nosniff"
        }
    )


@router.get("/{image_hash}/integrity")
def check_integrity(image_hash: str):

    image_hash = checked_hash(image_hash)

    try:

        return get_storage().verify_integrity(
            image_hash
        )

    except KeyError:

        raise HTTPException(
            status_code=404,
            detail="Image not found"
        )
