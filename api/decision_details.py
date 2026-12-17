import json
import sqlite3

from contextlib import closing

from api import config
from api.blockchain import get_web3, get_contract
from web3 import Web3


def get_decision_details(decision):

    result = {
        **decision,
        "detailsAvailable": False,
        "transactionHash": None,
        "transactionUrl": None,
        "categoryProbabilities": None,
        "tagProbabilities": None,
        "qualityFactors": None,
        "qualityTarget": None,
        "inferenceSeconds": None
    }

    if not config.JOURNAL_PATH.is_file():
        return result

    with closing(
        sqlite3.connect(config.JOURNAL_PATH)
    ) as conn:

        conn.row_factory = sqlite3.Row

        rows = conn.execute("""
            SELECT report
            FROM transactions
            WHERE status = 'confirmed'
        """).fetchall()

    for row in rows:

        report = json.loads(row["report"])

        if report.get("decisionId") != decision["decisionId"]:
            continue

        prediction = report.get("prediction", {})

        if report.get("modelId") != decision["modelId"]:
            continue

        if report.get("author", "").lower() != decision["author"].lower():
            continue

        fields = [
            "imageHash",
            "modelHash",
            "modelVersion",
            "tagsMask",
            "quality",
            "confidence"
        ]

        if any(
            prediction.get(field) != decision[field]
            for field in fields
        ):
            continue

        tx_hash = report.get("transactionHash")

        if not tx_hash:
            continue

        w3 = get_web3()

        receipt = w3.eth.get_transaction_receipt(
            tx_hash
        )

        if receipt.status != 1:
            continue

        registry = get_contract("MLRegistry")

        events = registry.events.DecisionRecorded().process_receipt(
            receipt
        )

        verified = any(
            event["address"].lower() == registry.address.lower()
            and event["args"]["decisionId"] == decision["decisionId"]
            and event["args"]["modelId"] == decision["modelId"]
            and Web3.to_hex(event["args"]["imageHash"]) == decision["imageHash"]
            for event in events
        )

        if not verified:
            continue

        result.update({
            "detailsAvailable": True,
            "transactionHash": tx_hash,
            "transactionUrl": (
                f"{config.EXPLORER_URL}/tx/{tx_hash}"
                if config.EXPLORER_URL
                else None
            ),
            "blockNumber": receipt.blockNumber,
            "gasUsed": receipt.gasUsed,
            "categoryProbabilities": prediction.get(
                "categoryProbabilities"
            ),
            "tagProbabilities": prediction.get(
                "tagProbabilities"
            ),
            "qualityFactors": prediction.get(
                "qualityFactors"
            ),
            "qualityTarget": prediction.get(
                "qualityTarget"
            ),
            "inferenceSeconds": prediction.get(
                "inferenceSeconds"
            ),
            "isStub": prediction.get("isStub")
        })

        break

    return result
