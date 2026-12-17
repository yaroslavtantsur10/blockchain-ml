from fastapi import FastAPI

app = FastAPI(
    title="PhotoChain API",
    version="1.0.0",
    description=(
        "REST API for decentralized image marketplace "
        "with automatic ML categorization, tagging "
        "and technical quality assessment."
    )
)


@app.get("/", tags=["System"])
def root():

    return {
        "name": "PhotoChain",
        "version": "1.0.0",
        "documentation": "/docs"
    }


@app.get("/health", tags=["System"])
def health():

    return {
        "status": "ok",
        "service": "photochain-api"
    }

from api.images import router as images_router

app.include_router(images_router)

from api import config


@app.get("/api/config", tags=["System"])
def get_config():

    return {
        "network": config.NETWORK,
        "chainId": config.CHAIN_ID,
        "contracts": config.CONTRACTS,
        "modelId": config.MODEL_ID,
        "explorerUrl": config.EXPLORER_URL,
        "maxImageBytes": config.MAX_IMAGE_BYTES,
        "categories": config.CATEGORIES,
        "tags": config.TAGS,
        "allowedFormats": list(
            config.ALLOWED_FORMATS.keys()
        )
    }

from api.blockchain import (
    BlockchainUnavailable,
    get_request,
    get_decision
)

from fastapi import HTTPException


@app.get("/api/requests/{request_id}", tags=["ML"])
def read_request(request_id: int):

    try:
        return get_request(request_id)

    except KeyError:
        raise HTTPException(
            status_code=404,
            detail="Request not found"
        )

    except BlockchainUnavailable:
        raise HTTPException(
            status_code=503,
            detail="Blockchain unavailable"
        )


@app.get("/api/decisions/{decision_id}", tags=["ML"])
def read_decision(decision_id: int):

    try:
        from api.decision_details import get_decision_details

        decision = get_decision(decision_id)

        return get_decision_details(decision)

    except KeyError:
        raise HTTPException(
            status_code=404,
            detail="Decision not found"
        )

    except BlockchainUnavailable:
        raise HTTPException(
            status_code=503,
            detail="Blockchain unavailable"
        )

from fastapi import Query

from api import config
from api.listings import search_listings


@app.get("/api/listings", tags=["Marketplace"])
def read_listings(
    category: str | None = None,
    tag: str | None = None,
    min_quality: int = Query(0, ge=0, le=100),
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0)
):

    if category is not None and category not in config.CATEGORIES:
        raise HTTPException(
            status_code=422,
            detail="Unknown category"
        )

    if tag is not None and tag not in config.TAGS:
        raise HTTPException(
            status_code=422,
            detail="Unknown tag"
        )

    try:
        return search_listings(
            category=category,
            tag=tag,
            min_quality=min_quality,
            limit=limit,
            offset=offset
        )

    except BlockchainUnavailable:
        raise HTTPException(
            status_code=503,
            detail="Blockchain unavailable"
        )

    except Exception as error:
        raise HTTPException(
            status_code=503,
            detail="Marketplace data unavailable"
        ) from error

import re

from api.audit import get_image_audit


@app.get("/api/audit/{image_hash}", tags=["Audit"])
def read_audit(image_hash: str):

    if not re.fullmatch(
        r"0x[0-9a-fA-F]{64}",
        image_hash
    ):
        raise HTTPException(
            status_code=422,
            detail="Invalid image hash"
        )

    try:
        return get_image_audit(
            image_hash.lower()
        )

    except BlockchainUnavailable:
        raise HTTPException(
            status_code=503,
            detail="Blockchain unavailable"
        )

    except Exception as error:
        raise HTTPException(
            status_code=503,
            detail="Blockchain audit unavailable"
        ) from error


# PhotoChain frontend
from pathlib import Path as FrontendPath
from fastapi.staticfiles import StaticFiles

FRONTEND_DIR = (
    FrontendPath(__file__).resolve().parents[1]
    / "frontend"
)

app.mount(
    "/frontend",
    StaticFiles(
        directory=str(FRONTEND_DIR),
        html=True
    ),
    name="frontend"
)
