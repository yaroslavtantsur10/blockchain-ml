import hashlib
import json
import sys
import tempfile
import time
from pathlib import Path

import httpx
from eth_account import Account
from web3 import Web3

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "reports/lr4/reliability/e11_oracle_runs.json"

sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "oracle"))

import listener
from listener import EventListener
from worker import OracleWorker

if OUT.exists():
    raise RuntimeError(
        "Results already exist. Check state before running again."
    )

deployment = json.loads(
    (ROOT / "reports/lr4/scenario/local_deployment.json")
    .read_text(encoding="utf-8-sig")
)

w3 = Web3(Web3.HTTPProvider(
    "http://127.0.0.1:8545",
    request_kwargs={"timeout": 30}
))

if not w3.is_connected() or w3.eth.chain_id != 31337:
    raise RuntimeError("Expected local Hardhat")

artifact = json.loads(
    (ROOT / "artifacts/contracts/MLRegistry.sol/MLRegistry.json")
    .read_text(encoding="utf-8-sig")
)

registry = w3.eth.contract(
    address=Web3.to_checksum_address(
        deployment["contracts"]["MLRegistry"]
    ),
    abi=artifact["abi"]
)

if not w3.eth.get_code(registry.address):
    raise RuntimeError("Registry not deployed")

Account.enable_unaudited_hdwallet_features()

oracle = Account.from_mnemonic(
    " ".join(["test"] * 11 + ["junk"]),
    account_path="m/44'/60'/0'/0/3"
)

if oracle.address.lower() != deployment["accounts"]["oracle"].lower():
    raise RuntimeError("Unexpected local oracle")

folder = ROOT / "data/raw/seg_test/seg_test/street"

images = [
    path for path in sorted(folder.glob("*.jpg"))
    if path.name != "20066.jpg"
][:5]

if len(images) != 5:
    raise RuntimeError("Expected five images")

hashes = [
    "0x" + hashlib.sha256(path.read_bytes()).hexdigest()
    for path in images
]

if len(set(hashes)) != 5:
    raise RuntimeError("Images have duplicate hashes")

worker = OracleWorker(
    rpc_url=deployment["rpcUrl"],
    private_key=oracle.key.hex(),
    registry_address=registry.address,
    model_id=deployment["modelId"],
    db_path=ROOT / "data/storage/lr4_scenario.sqlite3",
    chain_id=31337
)

if worker.journal.unfinished_requests():
    raise RuntimeError("Oracle journal has unfinished requests")

runs = []

def save():
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(
        json.dumps(runs, indent=2),
        encoding="utf-8"
    )

with httpx.Client(timeout=30, trust_env=False) as client:
    config = client.get(
        "http://127.0.0.1:8002/api/config"
    )
    config.raise_for_status()

    actual = config.json()["contracts"]["MLRegistry"]

    if actual.lower() != registry.address.lower():
        raise RuntimeError("API registry mismatch")

    for number, (path, image_hash) in enumerate(
        zip(images, hashes), 1
    ):
        print(f"\nRUN {number}/5: {path.name}", flush=True)

        content = path.read_bytes()

        upload = client.post(
            "http://127.0.0.1:8002/api/images",
            files={
                "file": (path.name, content, "image/jpeg")
            }
        )
        upload.raise_for_status()

        if upload.json()["imageHash"].lower() != image_hash.lower():
            raise RuntimeError("Uploaded hash mismatch")

        request_id = registry.functions.nextRequestId().call()

        tx = registry.functions.requestAnalysis(
            Web3.to_bytes(hexstr=image_hash)
        ).transact({
            "from": deployment["accounts"]["author"]
        })

        row = {
            "run": number,
            "image": path.name,
            "imageHash": image_hash,
            "requestId": request_id,
            "requestTransactionHash": Web3.to_hex(tx),
            "stage": "submitted"
        }

        runs.append(row)
        save()

        print("Request:", request_id, row["requestTransactionHash"],
              flush=True)

        receipt = w3.eth.wait_for_transaction_receipt(
            tx, timeout=60
        )

        if receipt.status != 1:
            raise RuntimeError("Request transaction failed")

        url = (
            f"http://127.0.0.1:8002/api/requests/{request_id}"
        )

        time.sleep(6)

        response = client.get(url)
        response.raise_for_status()
        pending = response.json()

        row["afterWait"] = pending
        row["stage"] = "checked_pending"
        save()

        if (
            pending["status"] != "pending"
            or pending["decisionId"] != 0
            or pending["imageHash"].lower() != image_hash.lower()
        ):
            raise RuntimeError(
                "Unexpected request state after waiting"
            )

        with tempfile.TemporaryDirectory(
            prefix="photochain_e11_queue_"
        ) as temp:
            old_root = listener.ROOT
            listener.ROOT = Path(temp)
            service = None

            try:
                service = EventListener(
                    worker,
                    start_block=receipt.blockNumber,
                    submit=True
                )

                service.scan_events()

                found = service.db.execute(
                    "SELECT status FROM queue WHERE request_id = ?",
                    (request_id,)
                ).fetchone()

                if found is None:
                    raise RuntimeError("Request not found in queue")

                service.process_queue()

                state = service.db.execute(
                    "SELECT status FROM queue WHERE request_id = ?",
                    (request_id,)
                ).fetchone()[0]

                if state != "confirmed":
                    raise RuntimeError("Queue status: " + state)

            finally:
                if service is not None:
                    service.db.close()

                listener.ROOT = old_root

        response = client.get(url)
        response.raise_for_status()
        confirmed = response.json()

        row["afterRecovery"] = confirmed
        row["stage"] = "confirmed"
        save()

        if (
            confirmed["status"] != "confirmed"
            or confirmed["decisionId"] == 0
            or confirmed["imageHash"].lower() != image_hash.lower()
        ):
            raise RuntimeError("Decision verification failed")

        print(
            "PASSED:",
            "pending after 6 seconds,",
            "decision", confirmed["decisionId"],
            flush=True
        )

if len(runs) != 5 or any(
    row["stage"] != "confirmed" for row in runs
):
    raise RuntimeError("Incomplete series")

print("\nE11 ORACLE RECOVERY: 5/5 PASSED")
print("Results:", OUT)
