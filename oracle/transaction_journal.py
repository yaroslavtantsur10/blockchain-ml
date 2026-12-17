import json
import sqlite3
from contextlib import closing
from pathlib import Path


class TransactionJournal:

    def __init__(self, db_path):

        self.path = Path(db_path)
        self.path.parent.mkdir(
            parents=True, exist_ok=True
        )

        with closing(sqlite3.connect(self.path)) as conn, conn:

            conn.execute("""
                CREATE TABLE IF NOT EXISTS transactions (
                    request_id INTEGER PRIMARY KEY,
                    tx_hash TEXT NOT NULL UNIQUE,
                    raw_tx BLOB NOT NULL,
                    report TEXT NOT NULL,
                    status TEXT NOT NULL,
                    updated_at TEXT DEFAULT CURRENT_TIMESTAMP
                )
            """)

    def save(self, request_id, tx_hash, raw_tx, report):

        with closing(sqlite3.connect(self.path)) as conn, conn:

            conn.execute("""
                INSERT INTO transactions(
                    request_id, tx_hash, raw_tx,
                    report, status
                )
                VALUES (?, ?, ?, ?, 'prepared')
            """, (
                int(request_id),
                tx_hash,
                bytes(raw_tx),
                json.dumps(report, ensure_ascii=False)
            ))

    def get(self, request_id):

        with closing(sqlite3.connect(self.path)) as conn, conn:

            row = conn.execute("""
                SELECT tx_hash, raw_tx, report, status
                FROM transactions
                WHERE request_id = ?
            """, (int(request_id),)).fetchone()

        if row is None:
            return None

        return {
            "transactionHash": row[0],
            "rawTransaction": row[1],
            "report": json.loads(row[2]),
            "status": row[3]
        }

    def update(self, request_id, status, report=None):

        allowed = {
            "prepared",
            "submitted",
            "confirmed",
            "reverted"
        }

        if status not in allowed:
            raise ValueError("Invalid transaction status")

        with closing(sqlite3.connect(self.path)) as conn, conn:

            cursor = conn.execute("""
                UPDATE transactions
                SET status = ?,
                    report = COALESCE(?, report),
                    updated_at = CURRENT_TIMESTAMP
                WHERE request_id = ?
            """, (
                status,
                json.dumps(report, ensure_ascii=False)
                if report is not None else None,
                int(request_id)
            ))

            if cursor.rowcount != 1:
                raise KeyError("Transaction not found")

    def unfinished_requests(self):

        with closing(sqlite3.connect(self.path)) as conn:

            rows = conn.execute(
                "SELECT request_id FROM transactions "
                "WHERE status IN ('prepared', 'submitted') "
                "ORDER BY request_id"
            ).fetchall()

        return [row[0] for row in rows]
