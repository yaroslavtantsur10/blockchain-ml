import hashlib
import sqlite3

from contextlib import closing
from pathlib import Path


class ImageStorage:

    def __init__(self, db_path):

        self.db_path = Path(db_path)

        self.db_path.parent.mkdir(
            parents=True,
            exist_ok=True
        )

        with closing(sqlite3.connect(self.db_path)) as conn, conn:

            conn.execute("""
                CREATE TABLE IF NOT EXISTS images (
                    image_hash TEXT PRIMARY KEY,
                    filename TEXT NOT NULL,
                    content BLOB NOT NULL,
                    size_bytes INTEGER NOT NULL,
                    created_at TEXT NOT NULL
                        DEFAULT CURRENT_TIMESTAMP
                )
            """)

    @staticmethod
    def calculate_hash(content):

        return "0x" + hashlib.sha256(content).hexdigest()

    def save_image(self, image_path):

        path = Path(image_path)

        return self.save_bytes(
            path.read_bytes(),
            path.name
        )

    def save_bytes(self, content, filename):

        if not content:
            raise ValueError("Empty image")

        image_hash = self.calculate_hash(content)

        with closing(sqlite3.connect(self.db_path)) as conn, conn:

            conn.execute("""
                INSERT INTO images (
                    image_hash, filename,
                    content, size_bytes
                )
                VALUES (?, ?, ?, ?)
                ON CONFLICT(image_hash) DO NOTHING
            """, (
                image_hash,
                filename,
                content,
                len(content)
            ))

        return image_hash

    def get_image(self, image_hash):

        with closing(sqlite3.connect(self.db_path)) as conn:

            row = conn.execute("""
                SELECT content
                FROM images
                WHERE image_hash = ?
            """, (image_hash,)).fetchone()

        if row is None:
            raise KeyError("Image not found")

        return bytes(row[0])

    def get_metadata(self, image_hash):

        with closing(sqlite3.connect(self.db_path)) as conn:

            conn.row_factory = sqlite3.Row

            row = conn.execute("""
                SELECT image_hash, filename,
                       size_bytes, created_at
                FROM images
                WHERE image_hash = ?
            """, (image_hash,)).fetchone()

        if row is None:
            raise KeyError("Image not found")

        return dict(row)

    def verify_integrity(self, expected_hash):

        content = self.get_image(expected_hash)

        actual_hash = self.calculate_hash(content)

        return {
            "expected_hash": expected_hash,
            "actual_hash": actual_hash,
            "valid": actual_hash == expected_hash
        }
