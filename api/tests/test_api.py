import hashlib

import httpx
import pytest


BASE_URL = "http://127.0.0.1:8000"

IMAGE_HASH = (
    "0xcfcf69a15267f9fefc9c150db868a6550"
    "e6c0ccd66655748913b09473d0292f6"
)


@pytest.fixture(scope="module")
def client():

    with httpx.Client(
        base_url=BASE_URL,
        timeout=30
    ) as session:

        yield session


def test_root(client):

    assert client.get("/").status_code == 200


def test_health(client):

    response = client.get("/health")

    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_openapi(client):

    response = client.get("/openapi.json")

    assert response.status_code == 200

    paths = response.json()["paths"]

    assert "/api/listings" in paths
    assert "/api/decisions/{decision_id}" in paths
    assert "/api/audit/{image_hash}" in paths


def test_swagger(client):

    assert client.get("/docs").status_code == 200


def test_config(client):

    assert client.get("/api/config").status_code == 200


def test_image_download(client):

    response = client.get(
        f"/api/images/{IMAGE_HASH}"
    )

    assert response.status_code == 200

    actual = "0x" + hashlib.sha256(
        response.content
    ).hexdigest()

    assert actual == IMAGE_HASH


def test_image_integrity(client):

    response = client.get(
        f"/api/images/{IMAGE_HASH}/integrity"
    )

    assert response.status_code == 200

    data = response.json()

    assert data["valid"] is True
    assert data["actual_hash"] == IMAGE_HASH


def test_duplicate_upload(client):

    original = client.get(
        f"/api/images/{IMAGE_HASH}"
    )

    response = client.post(
        "/api/images",
        files={
            "file": (
                "10004.jpg",
                original.content,
                "image/jpeg"
            )
        }
    )

    assert response.status_code in (200, 201)
    assert response.json()["imageHash"] == IMAGE_HASH


def test_request(client):

    response = client.get("/api/requests/1")

    assert response.status_code == 200

    data = response.json()

    assert data["status"] == "confirmed"
    assert data["decisionId"] == 1
    assert data["imageHash"] == IMAGE_HASH


def test_unknown_request(client):

    assert client.get(
        "/api/requests/999999"
    ).status_code == 404


def test_decision(client):

    response = client.get("/api/decisions/1")

    assert response.status_code == 200

    data = response.json()

    assert data["category"] == "street"
    assert data["quality"] == 64
    assert data["confidence"] == 7698
    assert data["tagsMask"] == 9760


def test_decision_details(client):

    data = client.get(
        "/api/decisions/1"
    ).json()

    assert data["detailsAvailable"] is True
    assert data["transactionHash"]
    assert data["isStub"] is False
    assert len(data["categoryProbabilities"]) == 6
    assert len(data["tagProbabilities"]) == 8
    assert len(data["qualityFactors"]) == 6


def test_unknown_decision(client):

    assert client.get(
        "/api/decisions/999999"
    ).status_code == 404


@pytest.mark.parametrize(
    "params,expected",
    [
        ({}, 1),
        ({"category": "street"}, 1),
        ({"category": "forest"}, 0),
        ({"tag": "architecture"}, 1),
        ({"tag": "water"}, 0),
        ({"min_quality": 90}, 0),
        ({
            "tag": "urban",
            "min_quality": 60
        }, 1)
    ]
)
def test_listing_search(client, params, expected):

    response = client.get(
        "/api/listings",
        params=params
    )

    assert response.status_code == 200
    assert response.json()["total"] == expected


def test_listing_pagination(client):

    response = client.get(
        "/api/listings",
        params={"offset": 1}
    )

    assert response.status_code == 200
    assert response.json()["total"] == 1
    assert response.json()["items"] == []


def test_invalid_tag(client):

    response = client.get(
        "/api/listings",
        params={"tag": "unknown"}
    )

    assert response.status_code == 422


def test_audit(client):

    response = client.get(
        f"/api/audit/{IMAGE_HASH}"
    )

    assert response.status_code == 200

    data = response.json()

    assert data["source"] == "blockchain"
    assert data["total"] == 4

    assert [
        item["event"]
        for item in data["events"]
    ] == [
        "AnalysisRequested",
        "DecisionRecorded",
        "ImageMinted",
        "ListingCreated"
    ]


def test_invalid_audit_hash(client):

    assert client.get(
        "/api/audit/invalid"
    ).status_code == 422


def test_unknown_image_audit(client):

    unknown = "0x" + "0" * 64

    response = client.get(
        f"/api/audit/{unknown}"
    )

    assert response.status_code == 200
    assert response.json()["total"] == 0
