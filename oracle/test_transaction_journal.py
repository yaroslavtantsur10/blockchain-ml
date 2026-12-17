import json
import tempfile
import sqlite3
from pathlib import Path

from transaction_journal import TransactionJournal

ROOT = Path(__file__).resolve().parents[1]

with tempfile.TemporaryDirectory() as folder:

    db = Path(folder) / "transactions.sqlite3"

    journal = TransactionJournal(db)

    tx_hash = "0x" + "ab" * 32

    raw_tx = b"simulated_signed_transaction"

    report = {
        "requestId": 1,
        "modelId": 2,
        "prediction": {
            "quality": 75,
            "confidence": 8961
        }
    }

    journal.save(1, tx_hash, raw_tx, report)

    saved = journal.get(1)

    assert saved["status"] == "prepared"
    assert saved["transactionHash"] == tx_hash
    assert saved["rawTransaction"] == raw_tx
    assert saved["report"] == report

    print("TRANSACTION PERSISTENCE PASSED")

    journal = TransactionJournal(db)

    assert journal.get(1) == saved

    print("TRANSACTION RESTART RECOVERY PASSED")

    try:
        journal.save(1, tx_hash, raw_tx, report)
    except sqlite3.IntegrityError:
        print("DUPLICATE TRANSACTION PREVENTED")
    else:
        raise AssertionError("Duplicate accepted")

    journal.update(1, "submitted")

    assert journal.get(1)["status"] == "submitted"

    print("SUBMITTED STATUS PASSED")

    report["decisionId"] = 1

    journal.update(1, "confirmed", report)

    final = journal.get(1)

    assert final["status"] == "confirmed"
    assert final["report"]["decisionId"] == 1

    print("CONFIRMED STATUS PASSED")

    journal.save(
        2,
        "0x" + "cd" * 32,
        raw_tx,
        {"requestId": 2}
    )

    journal.update(2, "reverted")

    assert journal.get(2)["status"] == "reverted"

    print("REVERTED STATUS PASSED")

summary = {
    "persistence_passed": True,
    "restart_recovery_passed": True,
    "duplicate_prevention_passed": True,
    "submitted_status_passed": True,
    "confirmed_status_passed": True,
    "reverted_status_passed": True,
    "tests_passed": 6,
    "simulated_transactions": True,
    "transactions_sent": 0
}

out = ROOT / "reports/lr3/oracle"
out.mkdir(parents=True, exist_ok=True)

(out / "transaction_journal_tests.json").write_text(
    json.dumps(summary, indent=2),
    encoding="utf-8"
)

print("ALL TRANSACTION JOURNAL TESTS PASSED")
