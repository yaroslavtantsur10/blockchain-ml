import hashlib
import sqlite3
import sys
import time
from pathlib import Path

import httpx
from fastapi import FastAPI, File, HTTPException, UploadFile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "ml"))

from inference import PhotoChainML

DB = ROOT / "data/storage/lr4_e09_pilot.sqlite3"
IMAGE = (
    ROOT / "data/raw/seg_test/seg_test/buildings/20057.jpg"
)

app = FastAPI(title="LR4 Centralized Pilot")


@app.on_event("startup")
def startup():
    app.state.model = PhotoChainML()

    with sqlite3.connect(DB) as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS listings (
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


@app.post("/pilot")
def pilot(file: UploadFile = File(...)):
    data = file.file.read()
    expected_hash = "0x" + hashlib.sha256(data).hexdigest()

    started = time.perf_counter()
    prediction = app.state.model.analyze_bytes(data)
    ml_seconds = time.perf_counter() - started

    if prediction["imageHash"] != expected_hash:
        raise HTTPException(500, "Image hash mismatch")

    price = 10**15
    fee = price * 500 // 10000

    with sqlite3.connect(DB) as conn:
        try:
            cursor = conn.execute("""
                INSERT INTO listings (
                    image_hash, category, quality,
                    seller, owner, price_wei, state
                ) VALUES (?, ?, ?, ?, ?, ?, ?)
            """, (
                expected_hash,
                prediction["category"],
                prediction["quality"],
                "author",
                "author",
                price,
                "active"
            ))
        except sqlite3.IntegrityError:
            raise HTTPException(
                409, "Image already used in pilot"
            )

        listing_id = cursor.lastrowid

        changed = conn.execute("""
            UPDATE listings
            SET owner = ?, state = ?,
                seller_credit = ?, platform_credit = ?
            WHERE id = ? AND state = ?
        """, (
            "buyer",
            "sold",
            price - fee,
            fee,
            listing_id,
            "active"
        )).rowcount

        if changed != 1:
            raise HTTPException(409, "Listing not active")

        row = conn.execute("""
            SELECT owner, seller_credit, platform_credit, state
            FROM listings WHERE id = ?
        """, (listing_id,)).fetchone()

        if row != ("buyer", price - fee, fee, "sold"):
            raise HTTPException(500, "Sale verification failed")

    return {
        "imageHash": expected_hash,
        "category": prediction["category"],
        "mlSeconds": ml_seconds,
        "listingId": listing_id,
        "owner": row[0],
        "sellerCreditWei": row[1],
        "platformCreditWei": row[2],
        "state": row[3]
    }
