import sys
import json
import time
import hashlib
from pathlib import Path

import httpx
import pandas as pd
from web3 import Web3
from eth_account import Account

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "reports/lr4/scenario"

sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "oracle"))

import listener as listener_module
from listener import EventListener, POLL_SECONDS
from worker import OracleWorker

BASE = "http://127.0.0.1:8002"

deployment = json.loads(
    (OUT / "local_deployment.json")
    .read_text(encoding="utf-8-sig")
)

assert deployment["chainId"] == 31337

if (OUT / "e04_raw.json").exists():
    raise RuntimeError("Scenario results already exist")

w3 = Web3(Web3.HTTPProvider(
    deployment["rpcUrl"],
    request_kwargs={"timeout": 30}
))

assert w3.eth.chain_id == 31337

accounts = deployment["accounts"]

author = accounts["author"]
buyer = accounts["buyer"]
platform = accounts["platform"]

def contract(name):

    path = (
        ROOT / "artifacts/contracts" /
        f"{name}.sol" / f"{name}.json"
    )

    artifact = json.loads(
        path.read_text(encoding="utf-8")
    )

    address = Web3.to_checksum_address(
        deployment["contracts"][name]
    )

    assert w3.eth.get_code(address)

    return w3.eth.contract(
        address=address,
        abi=artifact["abi"]
    )


registry = contract("MLRegistry")
nft = contract("ImageNFT")
market = contract("Marketplace")

assert registry.functions.nextRequestId().call() == 1
assert market.functions.nextListingId().call() == 1

Account.enable_unaudited_hdwallet_features()

oracle = Account.from_mnemonic(
    " ".join(["test"] * 11 + ["junk"]),
    account_path="m/44'/60'/0'/0/3"
)

assert oracle.address.lower() == accounts["oracle"].lower()

print("Loading real ML models...", flush=True)

started = time.perf_counter()

worker = OracleWorker(
    rpc_url=deployment["rpcUrl"],
    private_key=oracle.key.hex(),
    registry_address=registry.address,
    model_id=deployment["modelId"],
    db_path=ROOT / "data/storage/lr4_scenario.sqlite3",
    chain_id=31337
)

startup_seconds = time.perf_counter() - started

print(
    f"Oracle startup: {startup_seconds:.3f} s",
    flush=True
)

# Isolate listener state without modifying production code.
listener_module.ROOT = (
    ROOT / "data/storage/lr4_scenario_runtime"
)

service = EventListener(
    worker,
    start_block=w3.eth.block_number + 1,
    submit=True
)

# Measure the real decision transaction recovery path.
worker_module = sys.modules[OracleWorker.__module__]

original_recover = worker_module.recover_transaction

decision_timing = {}

def timed_recover(*args, **kwargs):

    started = time.perf_counter()

    try:
        return original_recover(*args, **kwargs)

    finally:
        decision_timing["seconds"] = (
            time.perf_counter() - started
        )

worker_module.recover_transaction = timed_recover

def send(function, sender):

    started = time.perf_counter()

    tx = function.transact({"from": sender})

    receipt = w3.eth.wait_for_transaction_receipt(
        tx, timeout=60
    )

    assert receipt.status == 1

    return {
        "seconds": time.perf_counter() - started,
        "hash": Web3.to_hex(tx),
        "gas": receipt.gasUsed,
        "block": receipt.blockNumber
    }


categories = [
    "buildings",
    "forest",
    "glacier",
    "mountain",
    "sea"
]

images = [
    sorted(
        (
            ROOT / "data/raw/seg_test/seg_test" /
            category
        ).glob("*.jpg")
    )[0]
    for category in categories
]

hashes = [
    "0x" + hashlib.sha256(
        path.read_bytes()
    ).hexdigest()
    for path in images
]

assert len(set(hashes)) == 5

price = w3.to_wei("0.001", "ether")
expected_fee = price * 500 // 10000

assert market.functions.feeBps().call() == 500

rows = []
details = []

try:

    with httpx.Client(
        timeout=30,
        trust_env=False
    ) as client:

        config = client.get(
            BASE + "/api/config"
        ).json()

        assert config["contracts"] == deployment["contracts"]

        for i, path in enumerate(images, 1):

            print(
                f"\nSCENARIO {i}/5: {path.name}",
                flush=True
            )

            total_started = time.perf_counter()

            content = path.read_bytes()
            image_hash = hashes[i - 1]

            started = time.perf_counter()

            response = client.post(
                BASE + "/api/images",
                files={
                    "file": (
                        path.name,
                        content,
                        "image/jpeg"
                    )
                }
            )

            response.raise_for_status()
            uploaded = response.json()

            assert uploaded["imageHash"] == image_hash
            assert uploaded["integrityValid"]

            upload_seconds = time.perf_counter() - started

            request_id = (
                registry.functions.nextRequestId().call()
            )

            request_tx = send(
                registry.functions.requestAnalysis(
                    Web3.to_bytes(hexstr=image_hash)
                ),
                author
            )

            # Execute the existing listener scan and queue logic.
            started = time.perf_counter()

            events = service.scan_events()

            assert events == 1

            scan_seconds = time.perf_counter() - started

            decision_timing.clear()

            started = time.perf_counter()

            service.process_queue()

            oracle_seconds = time.perf_counter() - started

            status, result_json = service.db.execute(
                "SELECT status, result FROM queue "
                "WHERE request_id = ?",
                (request_id,)
            ).fetchone()

            assert status == "confirmed"

            result = json.loads(result_json)
            prediction = result["prediction"]

            assert not prediction["isStub"]
            assert prediction["imageHash"] == image_hash
            assert prediction["modelHash"] == deployment["modelHash"]

            decision_id = result["decisionId"]

            ml_seconds = prediction["inferenceSeconds"]
            decision_seconds = decision_timing["seconds"]

            oracle_overhead = (
                oracle_seconds
                - ml_seconds
                - decision_seconds
            )

            assert oracle_overhead >= 0

            token_id = nft.functions.nextTokenId().call()

            mint_tx = send(
                nft.functions.mint(
                    Web3.to_bytes(hexstr=image_hash),
                    decision_id,
                    BASE + "/api/images/" + image_hash
                ),
                author
            )

            approve_tx = send(
                nft.functions.approve(
                    market.address, token_id
                ),
                author
            )

            listing_id = (
                market.functions.nextListingId().call()
            )

            expires = (
                w3.eth.get_block("latest").timestamp
                + 7 * 86400
            )

            listing_tx = send(
                market.functions.createListing(
                    token_id, price, expires
                ),
                author
            )

            started = time.perf_counter()

            response = client.get(
                BASE + "/api/listings",
                params={
                    "category": prediction["category"],
                    "limit": 20
                }
            )

            response.raise_for_status()

            found = response.json()["items"]

            assert any(
                item["listingId"] == listing_id
                for item in found
            )

            search_seconds = time.perf_counter() - started

            author_before = (
                market.functions.balances(author).call()
            )

            platform_before = (
                market.functions.balances(platform).call()
            )

            started = time.perf_counter()

            tx = market.functions.buy(
                listing_id
            ).transact({
                "from": buyer,
                "value": price
            })

            receipt = w3.eth.wait_for_transaction_receipt(
                tx, timeout=60
            )

            assert receipt.status == 1

            buy_seconds = time.perf_counter() - started

            assert nft.functions.ownerOf(
                token_id
            ).call().lower() == buyer.lower()

            assert market.functions.listings(
                listing_id
            ).call()[5] == 2

            assert (
                market.functions.balances(author).call()
                - author_before
            ) == price - expected_fee

            assert (
                market.functions.balances(platform).call()
                - platform_before
            ) == expected_fee

            response = client.get(
                BASE + "/api/images/" + image_hash
            )

            response.raise_for_status()

            assert (
                "0x" + hashlib.sha256(
                    response.content
                ).hexdigest()
            ) == image_hash

            total_seconds = (
                time.perf_counter() - total_started
            )

            row = {
                "scenario": i,
                "image": path.name,
                "true_category": path.parent.name,
                "predicted_category": prediction["category"],
                "upload_seconds": upload_seconds,
                "request_seconds": request_tx["seconds"],
                "event_scan_seconds": scan_seconds,
                "ml_seconds": ml_seconds,
                "decision_seconds": decision_seconds,
                "oracle_overhead_seconds": oracle_overhead,
                "mint_seconds": mint_tx["seconds"],
                "approve_seconds": approve_tx["seconds"],
                "listing_seconds": listing_tx["seconds"],
                "search_seconds": search_seconds,
                "buy_seconds": buy_seconds,
                "total_seconds": total_seconds,
                "success": True
            }

            rows.append(row)

            details.append({
                "scenario": i,
                "imageHash": image_hash,
                "requestId": request_id,
                "decisionId": decision_id,
                "tokenId": token_id,
                "listingId": listing_id,
                "prediction": prediction,
                "transactions": {
                    "request": request_tx,
                    "decision": {
                        "hash": result["transactionHash"],
                        "gas": result["gasUsed"],
                        "block": result["blockNumber"],
                        "seconds": decision_seconds
                    },
                    "mint": mint_tx,
                    "approve": approve_tx,
                    "listing": listing_tx,
                    "buy": {
                        "hash": Web3.to_hex(tx),
                        "gas": receipt.gasUsed,
                        "block": receipt.blockNumber,
                        "seconds": buy_seconds
                    }
                },
                "ownerVerified": True,
                "revenueVerified": True,
                "integrityVerified": True
            })

            pd.DataFrame(rows).to_csv(
                OUT / "e04_raw.csv", index=False
            )

            (OUT / "e04_raw.json").write_text(
                json.dumps(details, indent=2),
                encoding="utf-8"
            )

            print(
                f"SCENARIO {i} PASSED",
                f"| ML={ml_seconds:.3f}s",
                f"| TOTAL={total_seconds:.3f}s",
                flush=True
            )

        final = client.get(
            BASE + "/api/listings"
        )

        final.raise_for_status()

        assert final.json()["total"] == 0

finally:

    service.db.close()

    worker_module.recover_transaction = original_recover

df = pd.DataFrame(rows)

assert len(df) == 5
assert df["success"].all()

summary = {
    "network": "localhost",
    "scenarios": 5,
    "successful": 5,
    "oracle_startup_seconds": startup_seconds,
    "mean_total_seconds": float(df["total_seconds"].mean()),
    "min_total_seconds": float(df["total_seconds"].min()),
    "max_total_seconds": float(df["total_seconds"].max()),
    "mean_ml_seconds": float(df["ml_seconds"].mean()),
    "mean_decision_seconds": float(df["decision_seconds"].mean()),
    "oracle_poll_interval_seconds": POLL_SECONDS,
    "scheduled_poll_wait_included": False,
    "manual_actions_included": False,
    "owner_verified": True,
    "revenue_verified": True,
    "integrity_verified": True,
    "completed": True
}

(OUT / "e04_summary.json").write_text(
    json.dumps(summary, indent=2),
    encoding="utf-8"
)

print("\n", df.round(4).to_string(index=False))
print(json.dumps(summary, indent=2))
print("E04 COMPLETED")
