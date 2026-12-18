import hashlib
import sqlite3
import sys
import time
from pathlib import Path

from fastapi import FastAPI, File, HTTPException, UploadFile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "ml"))

from inference import PhotoChainML
from storage.image_storage import ImageStorage

DB = ROOT / "data/storage/lr4_e09_main.sqlite3"

app = FastAPI(title="LR4 Centralized Experiment")


@app.on_event("startup")
def startup():
    app.state.model = PhotoChainML()
    app.state.storage = ImageStorage(DB)

    with sqlite3.connect(DB) as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS e09_listings (
                id INTEGER PRIMARY KEY,
                image_hash TEXT NOT NULL UNIQUE,
                category TEXT NOT NULL,
                quality INTEGER NOT NULL,
                seller TEXT NOT NULL,
                owner TEXT NOT NULL,
                price_wei INTEGER NOT NULL,
                seller_credit INTEGER NOT NULL DEFAULT 0,
                platform_credit INTEGER NOT NULL DEFAULT 0,
                state TEXT NOT NULL
            )
        """)


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/scenario")
def scenario(file: UploadFile = File(...)):
    started = time.perf_counter()

    try:
        content = file.file.read()
    finally:
        file.file.close()

    expected_hash = "0x" + hashlib.sha256(content).hexdigest()

    image_hash = app.state.storage.save_bytes(
        content, file.filename or "image.jpg"
    )

    if image_hash != expected_hash:
        raise HTTPException(500, "Storage hash mismatch")

    if not app.state.storage.verify_integrity(image_hash)["valid"]:
        raise HTTPException(500, "Integrity check failed")

    prediction = app.state.model.analyze_bytes(content)

    if prediction["imageHash"] != image_hash:
        raise HTTPException(500, "Prediction hash mismatch")

    price = 10**15
    fee = price * 500 // 10000

    with sqlite3.connect(DB) as conn:
        try:
            cursor = conn.execute("""
                INSERT INTO e09_listings (
                    image_hash, category, quality,
                    seller, owner, price_wei, state
                ) VALUES (?, ?, ?, ?, ?, ?, ?)
            """, (
                image_hash,
                prediction["category"],
                prediction["quality"],
                "author",
                "author",
                price,
                "active"
            ))
        except sqlite3.IntegrityError:
            raise HTTPException(409, "Image already listed")

        listing_id = cursor.lastrowid

        found = conn.execute("""
            SELECT id FROM e09_listings
            WHERE category = ? AND state = 'active'
            ORDER BY id
        """, (prediction["category"],)).fetchall()

        if (listing_id,) not in found:
            raise HTTPException(500, "Listing not found")

        updated = conn.execute("""
            UPDATE e09_listings
            SET owner = ?, state = ?,
                seller_credit = ?, platform_credit = ?
            WHERE id = ? AND state = 'active'
        """, (
            "buyer",
            "sold",
            price - fee,
            fee,
            listing_id
        )).rowcount

        if updated != 1:
            raise HTTPException(409, "Listing not active")

        row = conn.execute("""
            SELECT owner, seller_credit, platform_credit, state
            FROM e09_listings WHERE id = ?
        """, (listing_id,)).fetchone()

        if row != ("buyer", price - fee, fee, "sold"):
            raise HTTPException(500, "Sale verification failed")

    stored = app.state.storage.get_image(image_hash)

    if hashlib.sha256(stored).digest() != hashlib.sha256(content).digest():
        raise HTTPException(500, "Stored file differs")

    return {
        "imageHash": image_hash,
        "category": prediction["category"],
        "modelHash": prediction["modelHash"],
        "listingId": listing_id,
        "owner": row[0],
        "sellerCreditWei": row[1],
        "platformCreditWei": row[2],
        "state": row[3],
        "serverSeconds": time.perf_counter() - started
    }

@app.get("/search")
def search(category: str):
    with sqlite3.connect(DB) as conn:
        rows = conn.execute("""
            SELECT id, image_hash, category, quality, state
            FROM e09_listings
            WHERE category = ?
            ORDER BY id
        """, (category,)).fetchall()

    return {
        "total": len(rows),
        "items": [
            {
                "listingId": row[0],
                "imageHash": row[1],
                "category": row[2],
                "quality": row[3],
                "state": row[4]
            }
            for row in rows
        ]
    }
