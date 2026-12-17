import json
import tempfile
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

from web3 import Web3
from web3.exceptions import TransactionNotFound

from transaction_journal import TransactionJournal
from transaction_recovery import recover_transaction

ROOT = Path(__file__).resolve().parents[1]

raw_tx = b"simulated_signed_transaction"
tx_hash = Web3.to_hex(Web3.keccak(raw_tx))

receipt = SimpleNamespace(
    status=1,
    transactionHash=Web3.keccak(raw_tx),
    blockNumber=101,
    gasUsed=154120
)

results = {}


def passed(name):
    results[name] = True
    print(name.upper(), "PASSED")


with tempfile.TemporaryDirectory() as folder:

    db = Path(folder) / "transactions.sqlite3"

    def prepare():
        journal = TransactionJournal(db)

        journal.save(
            1,
            tx_hash,
            raw_tx,
            {"requestId": 1}
        )

        return journal

    # 1. Transaction already confirmed.

    journal = prepare()

    w3 = Mock()
    w3.eth.get_transaction_receipt.return_value = receipt

    result = recover_transaction(w3, journal, 1)

    assert result.status == 1
    w3.eth.send_raw_transaction.assert_not_called()

    passed("already_confirmed")

    db.unlink()

    # 2. Transaction pending in blockchain.

    journal = prepare()

    w3 = Mock()

    w3.eth.get_transaction_receipt.side_effect = (
        TransactionNotFound("Pending")
    )

    w3.eth.get_transaction.return_value = {
        "hash": tx_hash
    }

    w3.eth.wait_for_transaction_receipt.return_value = receipt

    result = recover_transaction(w3, journal, 1)

    assert result.status == 1
    w3.eth.send_raw_transaction.assert_not_called()

    passed("pending_transaction")

    db.unlink()

    # 3. Restart before initial broadcast.

    journal = prepare()
    journal = TransactionJournal(db)

    w3 = Mock()

    w3.eth.get_transaction_receipt.side_effect = (
        TransactionNotFound("Not found")
    )

    w3.eth.get_transaction.side_effect = (
        TransactionNotFound("Not found")
    )

    w3.eth.send_raw_transaction.return_value = (
        Web3.keccak(raw_tx)
    )

    w3.eth.wait_for_transaction_receipt.return_value = receipt

    result = recover_transaction(w3, journal, 1)

    assert result.status == 1

    w3.eth.send_raw_transaction.assert_called_once_with(
        raw_tx
    )

    passed("restart_before_broadcast")

    db.unlink()

    # 4. RPC connection lost after accepting transaction.

    journal = prepare()

    w3 = Mock()

    w3.eth.get_transaction_receipt.side_effect = (
        TransactionNotFound("Pending")
    )

    w3.eth.get_transaction.side_effect = [
        TransactionNotFound("Not found"),
        {"hash": tx_hash}
    ]

    w3.eth.send_raw_transaction.side_effect = (
        ConnectionError("Simulated connection loss")
    )

    w3.eth.wait_for_transaction_receipt.return_value = receipt

    result = recover_transaction(w3, journal, 1)

    assert result.status == 1
    assert w3.eth.send_raw_transaction.call_count == 1

    passed("connection_loss_after_broadcast")

    db.unlink()

    # 5. Reverted transaction.

    journal = prepare()

    w3 = Mock()

    w3.eth.get_transaction_receipt.return_value = (
        SimpleNamespace(status=0)
    )

    try:
        recover_transaction(w3, journal, 1)

    except RuntimeError as error:
        assert "reverted" in str(error)

    else:
        raise AssertionError("Revert not detected")

    assert journal.get(1)["status"] == "reverted"

    w3.eth.send_raw_transaction.assert_not_called()

    passed("reverted_transaction")

    db.unlink()

    # 6. Corrupted signed transaction.

    journal = TransactionJournal(db)

    journal.save(
        1,
        tx_hash,
        b"corrupted_transaction",
        {"requestId": 1}
    )

    w3 = Mock()

    try:
        recover_transaction(w3, journal, 1)

    except RuntimeError as error:
        assert "hash mismatch" in str(error)

    else:
        raise AssertionError("Corruption not detected")

    w3.eth.send_raw_transaction.assert_not_called()

    passed("corrupted_transaction_rejected")

    db.unlink()

    # 7. Missing transaction in journal.

    journal = TransactionJournal(db)

    w3 = Mock()

    try:
        recover_transaction(w3, journal, 999)

    except KeyError:
        pass

    else:
        raise AssertionError("Missing transaction accepted")

    w3.eth.send_raw_transaction.assert_not_called()

    passed("missing_transaction_rejected")

summary = {
    "tests": results,
    "tests_passed": len(results),
    "tests_total": 7,
    "simulated_rpc": True,
    "transactions_sent": 0
}

out = ROOT / "reports/lr3/oracle"
out.mkdir(parents=True, exist_ok=True)

(out / "transaction_recovery_tests.json").write_text(
    json.dumps(summary, indent=2),
    encoding="utf-8"
)

print("ALL TRANSACTION RECOVERY TESTS PASSED")
