import json
import sqlite3
from pathlib import Path

root = Path.cwd()

source = root / "reports/lr4/load/local_deployment.json"
db = root / "data/storage/lr4_e09_search.sqlite3"

if db.exists():
    raise RuntimeError(
        "E09 search database already exists. "
        "Check it before repeating."
    )

report = json.loads(
    source.read_text(encoding="utf-8-sig")
)

items = report["items"]

if report["chainId"] != 31337 or len(items) != 10:
    raise ValueError("Unexpected E03 catalog")

categories = [
    "buildings", "forest", "glacier",
    "mountain", "sea", "street"
]

db.parent.mkdir(parents=True, exist_ok=True)

with sqlite3.connect(db) as conn:
    conn.execute("""
        CREATE TABLE listings (
            listing_id INTEGER PRIMARY KEY,
            image_hash TEXT NOT NULL UNIQUE,
            category TEXT NOT NULL,
            quality INTEGER NOT NULL,
            tag TEXT NOT NULL,
            state TEXT NOT NULL
        )
    """)

    for index, item in enumerate(items, 1):
        conn.execute("""
            INSERT INTO listings (
                listing_id, image_hash, category,
                quality, tag, state
            ) VALUES (?, ?, ?, ?, ?, ?)
        """, (
            item["listingId"],
            item["imageHash"],
            categories[index % 6],
            80 + index,
            "sky",
            "active"
        ))

    total = conn.execute(
        "SELECT COUNT(*) FROM listings WHERE state = 'active'"
    ).fetchone()[0]

    filtered = conn.execute("""
        SELECT listing_id
        FROM listings
        WHERE state = 'active'
          AND tag = 'sky'
          AND quality >= 85
        ORDER BY listing_id
    """).fetchall()

print("Database:", db)
print("Active listings:", total)
print("Filtered IDs:", [row[0] for row in filtered])

if total != 10 or filtered != [(i,) for i in range(5, 11)]:
    raise RuntimeError("Catalog verification failed")

print("E09 SEARCH CATALOG READY")
