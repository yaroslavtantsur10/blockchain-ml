import json
import sqlite3
import tempfile
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import listener

from listener import EventListener

ROOT = listener.ROOT

OUT = ROOT / "reports/lr3/oracle"
OUT.mkdir(parents=True, exist_ok=True)

image_hash = "0x" + "ab" * 32

worker = Mock()
worker.chain_id = 31337

worker.w3.to_hex.return_value = image_hash

worker.registry.functions.requests.return_value.call.return_value = (
    "0x" + "12" * 20,
    bytes.fromhex("ab" * 32),
    0
)

worker.process_request.side_effect = [
    ConnectionError("Simulated RPC failure"),
    {
        "requestId": 1,
        "status": "dry_run"
    }
]

with tempfile.TemporaryDirectory() as folder:

    listener.ROOT = Path(folder)

    service = EventListener(
        worker,
        start_block=100,
        submit=False
    )

    try:

        with service.db:
            service.db.execute("""
                INSERT INTO queue(request_id, image_hash)
                VALUES (1, ?)
            """, (image_hash,))

        service.process_queue()

        first = service.db.execute("""
            SELECT status, attempts, error, next_retry
            FROM queue WHERE request_id = 1
        """).fetchone()

        assert first[0] == "pending"
        assert first[1] == 1
        assert first[2] == "ConnectionError"
        assert first[3] > 0

        print("TEMPORARY FAILURE HANDLED")

        service.process_queue()

        assert worker.process_request.call_count == 1

        print("RETRY DELAY CHECK PASSED")

        with service.db:
            service.db.execute("""
                UPDATE queue SET next_retry = 0
                WHERE request_id = 1
            """)

        service.db.close()

        service = EventListener(
            worker,
            start_block=100,
            submit=False
        )

        service.process_queue()

        second = service.db.execute("""
            SELECT status, attempts, error
            FROM queue WHERE request_id = 1
        """).fetchone()

        assert second == ("dry_run", 1, None)

        print("RESTART RECOVERY PASSED")
        print("RETRY SUCCESS PASSED")

        service.process_queue()

        assert worker.process_request.call_count == 2

        print("DUPLICATE PROCESSING PREVENTED")

        worker.process_request.side_effect = ConnectionError(
            "Persistent simulated failure"
        )

        with service.db:
            service.db.execute("""
                INSERT INTO queue(request_id, image_hash)
                VALUES (2, ?)
            """, (image_hash,))

        for _ in range(listener.MAX_ATTEMPTS):

            with service.db:
                service.db.execute("""
                    UPDATE queue SET next_retry = 0
                    WHERE request_id = 2
                """)

            service.process_queue()

        failed = service.db.execute("""
            SELECT status, attempts
            FROM queue WHERE request_id = 2
        """).fetchone()

        assert failed == ("failed", listener.MAX_ATTEMPTS)

        print("MAXIMUM RETRIES CHECK PASSED")

        summary = {
            "temporary_failure_handled": True,
            "retry_delay_passed": True,
            "restart_recovery_passed": True,
            "retry_success_passed": True,
            "duplicate_processing_prevented": True,
            "maximum_retries_passed": True,
            "maximum_attempts": listener.MAX_ATTEMPTS,
            "simulated_errors": True,
            "transactions_sent": 0
        }

        (OUT / "retry_tests.json").write_text(
            json.dumps(summary, indent=2),
            encoding="utf-8"
        )

    finally:
        service.db.close()

print("ALL ORACLE RETRY TESTS PASSED")
