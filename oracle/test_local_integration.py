import os
import sys
import json
import logging
from pathlib import Path

from web3 import Web3

ROOT = Path(__file__).resolve().parents[1]

sys.path.insert(0, str(ROOT))

from worker import OracleWorker
from storage.image_storage import ImageStorage

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(message)s"
)

OUT = ROOT / "reports/lr3/oracle"

deployment = json.loads(
    (OUT / "local_deployment.json").read_text(
        encoding="utf-8-sig"
    )
)

assert deployment["chainId"] == 31337
assert deployment["verified"] is True

w3 = Web3(
    Web3.HTTPProvider(deployment["rpcUrl"])
)

assert w3.is_connected()
assert w3.eth.chain_id == 31337

worker = OracleWorker(
    rpc_url=deployment["rpcUrl"],
    private_key=os.environ["LOCAL_ORACLE_PRIVATE_KEY"],
    registry_address=deployment["contracts"]["MLRegistry"],
    model_id=deployment["modelId"],
    db_path=ROOT / "data/storage/local_photochain.sqlite3",
    chain_id=31337
)

assert worker.account.address.lower() == (
    deployment["accounts"]["oracle"].lower()
)

assert worker.engine.model_hash == deployment["modelHash"]

print("LOCAL ORACLE INITIALIZED")
print("MODEL ID:", worker.model_id)
print("MODEL HASH:", worker.engine.model_hash)
print("DEVICE:", worker.engine.device)

print("LOCAL ORACLE PREFLIGHT PASSED")
print("NO TRANSACTIONS SENT")

from listener import EventListener

image_path = (
    ROOT / "data/raw/seg_pred/seg_pred/10004.jpg"
)

assert image_path.is_file()

image_hash = worker.storage.save_image(image_path)

assert worker.storage.verify_integrity(
    image_hash
)["valid"]

print("IMAGE SAVED:", image_hash)
print("IMAGE INTEGRITY PASSED")

artifact_path = (
    ROOT / "artifacts/contracts/MLRegistry.sol/MLRegistry.json"
)

assert artifact_path.is_file(), "Contract artifact not found"

artifact = json.loads(
    artifact_path.read_text(encoding="utf-8-sig")
)

registry = w3.eth.contract(
    address=worker.registry.address,
    abi=artifact["abi"]
)

print("FULL CONTRACT ABI LOADED")

request_id = registry.functions.nextRequestId().call()

tx_hash = registry.functions.requestAnalysis(
    Web3.to_bytes(hexstr=image_hash)
).transact({
    "from": deployment["accounts"]["author"]
})

request_receipt = w3.eth.wait_for_transaction_receipt(
    tx_hash
)

assert request_receipt.status == 1

print("REQUEST ID:", request_id)
print("REQUEST TX:", Web3.to_hex(tx_hash))

request = registry.functions.requests(
    request_id
).call()

assert request[0].lower() == (
    deployment["accounts"]["author"].lower()
)

assert Web3.to_hex(request[1]) == image_hash
assert request[2] == 0

dry = worker.process_request(
    request_id,
    dry_run=True
)

assert dry["status"] == "dry_run"
assert dry["prediction"]["isStub"] is False
assert dry["prediction"]["imageHash"] == image_hash
assert dry["prediction"]["modelHash"] == deployment["modelHash"]

assert registry.functions.requests(
    request_id
).call()[2] == 0

print("REAL ML INFERENCE PASSED")
print(json.dumps(dry["prediction"], indent=2))

# Allow the listener to scan confirmed blocks.

w3.provider.make_request(
    "hardhat_mine",
    ["0x10"]
)

service = EventListener(
    worker,
    start_block=request_receipt.blockNumber,
    submit=True
)

try:

    service.scan_events()

    service.process_queue()

    row = service.db.execute("""
        SELECT status, result, error
        FROM queue
        WHERE request_id = ?
    """, (request_id,)).fetchone()

    assert row is not None, "Request not found in queue"

    print("QUEUE STATUS:", row[0])

    assert row[0] == "confirmed", row

    result = json.loads(row[1])

    assert result["status"] == "confirmed"
    assert result["prediction"]["isStub"] is False

    decision_id = registry.functions.requests(
        request_id
    ).call()[2]

    assert decision_id > 0
    assert result["decisionId"] == decision_id

    saved = worker.journal.get(request_id)

    assert saved["status"] == "confirmed"

    assert saved["transactionHash"] == (
        result["transactionHash"]
    )

    assert saved["report"] == result

    print("DECISION ID:", decision_id)
    print("DECISION TX:", result["transactionHash"])
    print("GAS USED:", result["gasUsed"])

    print("EVENT PROCESSING PASSED")
    print("ON-CHAIN DECISION VERIFIED")
    print("TRANSACTION JOURNAL VERIFIED")

    nonce_before = w3.eth.get_transaction_count(
        worker.account.address
    )

    service.process_queue()

    repeated = worker.process_request(
        request_id,
        dry_run=False
    )

    nonce_after = w3.eth.get_transaction_count(
        worker.account.address
    )

    assert nonce_before == nonce_after

    assert repeated["transactionHash"] == (
        result["transactionHash"]
    )

    assert repeated["decisionId"] == decision_id

    print("DUPLICATE TRANSACTION PREVENTED")

    summary = {
        "chainId": 31337,
        "imageFile": image_path.name,
        "imageHash": image_hash,
        "requestId": request_id,
        "requestTransactionHash": Web3.to_hex(tx_hash),
        "requestGasUsed": request_receipt.gasUsed,
        "decision": result,
        "imageIntegrityPassed": True,
        "dryRunPassed": True,
        "eventProcessingPassed": True,
        "journalVerified": True,
        "idempotencyPassed": True,
        "onChainVerified": True,
        "completed": True
    }

    (OUT / "local_integration.json").write_text(
        json.dumps(summary, indent=2),
        encoding="utf-8"
    )

finally:
    service.db.close()

print("ALL LOCAL INTEGRATION TESTS PASSED")
