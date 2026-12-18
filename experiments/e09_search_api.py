import sqlite3
from pathlib import Path

from fastapi import FastAPI, Query

ROOT = Path(__file__).resolve().parents[1]
DB = ROOT / "data/storage/lr4_e09_search.sqlite3"

app = FastAPI(title="LR4 Central Search")


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/api/listings")
def search(
    tag: str = "sky",
    min_quality: int = 0,
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0)
):
    # Открываем базу без права изменения.
    uri = DB.resolve().as_uri() + "?mode=ro"

    with sqlite3.connect(uri, uri=True) as conn:
        rows = conn.execute("""
            SELECT listing_id, image_hash, category, quality, state
            FROM listings
            WHERE state = 'active'
              AND tag = ?
              AND quality >= ?
            ORDER BY listing_id
        """, (tag, min_quality)).fetchall()

    return {
        "total": len(rows),
        "limit": limit,
        "offset": offset,
        "items": [
            {
                "listingId": row[0],
                "imageHash": row[1],
                "category": row[2],
                "quality": row[3],
                "state": row[4]
            }
            for row in rows[offset:offset + limit]
        ]
    }
