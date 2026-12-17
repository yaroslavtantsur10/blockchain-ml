import argparse
import json
import logging
import sqlite3
import time

from worker import ROOT, create_sepolia_worker

LOGGER = logging.getLogger("photochain.listener")

POLL_SECONDS = 5
MAX_ATTEMPTS = 5
BLOCK_BATCH = 10
CONFIRMATIONS = 2


class EventListener:

    def __init__(self, worker, start_block, submit=False):

        self.worker = worker
        self.submit = submit

        mode = "live" if submit else "dry"

        self.folder = ROOT / "data/storage/oracle"
        self.folder.mkdir(parents=True, exist_ok=True)

        self.db = sqlite3.connect(
            self.folder / f"queue-{worker.chain_id}-{mode}.sqlite3"
        )

        self.db.execute("""
            CREATE TABLE IF NOT EXISTS queue (
                request_id INTEGER PRIMARY KEY,
                image_hash TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'pending',
                attempts INTEGER NOT NULL DEFAULT 0,
                next_retry REAL NOT NULL DEFAULT 0,
                result TEXT,
                error TEXT
            )
        """)

        self.db.execute("""
            CREATE TABLE IF NOT EXISTS state (
                name TEXT PRIMARY KEY,
                value INTEGER NOT NULL
            )
        """)

        self.db.execute("""
            INSERT OR IGNORE INTO state(name, value)
            VALUES ('next_block', ?)
        """, (start_block,))

        self.db.commit()

    def scan_events(self):

        start = self.db.execute("""
            SELECT value FROM state
            WHERE name = 'next_block'
        """).fetchone()[0]

        latest = (
            self.worker.w3.eth.block_number
            - (1 if self.worker.w3.eth.chain_id == 31337 else CONFIRMATIONS) + 1
        )

        if start > latest:
            return 0

        end = min(start + BLOCK_BATCH - 1, latest)

        events = (
            self.worker.registry.events.AnalysisRequested()
            .get_logs(from_block=start, to_block=end)
        )

        with self.db:

            for event in events:

                args = event["args"]

                self.db.execute("""
                    INSERT OR IGNORE INTO queue(
                        request_id, image_hash
                    )
                    VALUES (?, ?)
                """, (
                    int(args["requestId"]),
                    self.worker.w3.to_hex(args["imageHash"])
                ))

            self.db.execute("""
                UPDATE state SET value = ?
                WHERE name = 'next_block'
            """, (end + 1,))

        LOGGER.info(
            "Scanned blocks %s-%s events=%s",
            start, end, len(events)
        )

        return len(events)

    def process_queue(self):

        rows = self.db.execute("""
            SELECT request_id, attempts, image_hash
            FROM queue
            WHERE status = 'pending'
            AND next_retry <= ?
            ORDER BY request_id
        """, (time.time(),)).fetchall()

        for request_id, attempts, image_hash in rows:

            try:

                _, current_hash, _ = (
                    self.worker.registry.functions.requests(
                        request_id
                    ).call()
                )

                if self.worker.w3.to_hex(current_hash) != image_hash:
                    raise ValueError("Request hash mismatch")

                result = self.worker.process_request(
                    request_id,
                    dry_run=not self.submit
                )

                with self.db:
                    self.db.execute("""
                        UPDATE queue
                        SET status = ?, result = ?, error = NULL
                        WHERE request_id = ?
                    """, (
                        result["status"],
                        json.dumps(result, ensure_ascii=False),
                        request_id
                    ))

                LOGGER.info(
                    "Request %s status=%s",
                    request_id, result["status"]
                )

            except Exception as error:

                attempts += 1

                status = (
                    "failed"
                    if attempts >= MAX_ATTEMPTS
                    else "pending"
                )

                delay = min(5 * 2 ** (attempts - 1), 120)

                with self.db:
                    self.db.execute("""
                        UPDATE queue
                        SET attempts = ?,
                            status = ?,
                            next_retry = ?,
                            error = ?
                        WHERE request_id = ?
                    """, (
                        attempts,
                        status,
                        time.time() + delay,
                        type(error).__name__,
                        request_id
                    ))

                LOGGER.warning(
                    "Request %s attempt=%s status=%s error=%s",
                    request_id,
                    attempts,
                    status,
                    type(error).__name__
                )

    def run(self, once=False):

        LOGGER.info(
            "Listener started submit=%s",
            self.submit
        )

        try:

            while True:

                try:
                    self.scan_events()
                    self.process_queue()

                except Exception as error:

                    LOGGER.warning(
                        "Polling error: %s",
                        type(error).__name__
                    )

                    if once:
                        raise

                if once:
                    break

                time.sleep(POLL_SECONDS)

        except KeyboardInterrupt:
            LOGGER.info("Listener stopped")

        finally:
            self.db.close()


def main():

    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--from-block",
        type=int,
        required=True
    )

    parser.add_argument(
        "--once",
        action="store_true"
    )

    parser.add_argument(
        "--submit",
        action="store_true",
        help="Enable real blockchain transactions"
    )

    args = parser.parse_args()

    folder = ROOT / "data/storage/oracle"
    folder.mkdir(parents=True, exist_ok=True)

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(message)s",
        handlers=[
            logging.StreamHandler(),
            logging.FileHandler(
                folder / "oracle.log",
                encoding="utf-8"
            )
        ]
    )

    worker = create_sepolia_worker()

    listener = EventListener(
        worker,
        start_block=args.from_block,
        submit=args.submit
    )

    listener.run(once=args.once)


if __name__ == "__main__":
    main()
