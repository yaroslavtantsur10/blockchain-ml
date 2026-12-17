import json
import time

from functools import lru_cache

from web3 import Web3

from api import config


class BlockchainUnavailable(RuntimeError):
    pass


@lru_cache(maxsize=1)
def get_web3():

    return Web3(
        Web3.HTTPProvider(
            config.RPC_URL,
            request_kwargs={"timeout": 10}
        )
    )


@lru_cache(maxsize=3)
def get_contract(name):

    artifact_path = (
        config.ROOT /
        "artifacts" /
        "contracts" /
        f"{name}.sol" /
        f"{name}.json"
    )

    artifact = json.loads(
        artifact_path.read_text(
            encoding="utf-8-sig"
        )
    )

    return get_web3().eth.contract(
        address=Web3.to_checksum_address(
            config.CONTRACTS[name]
        ),
        abi=artifact["abi"]
    )


def check_network():

    w3 = get_web3()

    for attempt in range(3):

        try:
            chain_id = w3.eth.chain_id

        except Exception as error:

            if attempt == 2:
                raise BlockchainUnavailable(
                    "Blockchain connection failed"
                ) from error

            time.sleep(0.5 * (2 ** attempt))
            continue

        if chain_id != config.CHAIN_ID:
            raise BlockchainUnavailable(
                "Incorrect blockchain network"
            )

        return w3


def decode_tags(mask):

    categories = [
        name
        for index, name in enumerate(
            config.CATEGORIES
        )
        if mask & (1 << index)
    ]

    tags = [
        name
        for index, name in enumerate(
            config.TAGS
        )
        if mask & (1 << (index + 6))
    ]

    return {
        "category": (
            categories[0]
            if len(categories) == 1
            else None
        ),
        "tags": tags,
        "tagsMask": mask
    }


def get_request(request_id):

    check_network()

    registry = get_contract("MLRegistry")

    if request_id < 1:
        raise KeyError("Request not found")

    if request_id >= registry.functions.nextRequestId().call():
        raise KeyError("Request not found")

    author, image_hash, decision_id = (
        registry.functions.requests(
            request_id
        ).call()
    )

    return {
        "requestId": request_id,
        "author": author,
        "imageHash": Web3.to_hex(image_hash),
        "decisionId": decision_id,
        "status": (
            "confirmed"
            if decision_id
            else "pending"
        )
    }


def get_decision(decision_id):

    check_network()

    registry = get_contract("MLRegistry")

    if decision_id < 1:
        raise KeyError("Decision not found")

    if decision_id >= registry.functions.nextDecisionId().call():
        raise KeyError("Decision not found")

    (
        author,
        quality,
        confidence,
        image_hash,
        model_id,
        tags_mask
    ) = registry.functions.getDecision(
        decision_id
    ).call()

    model_hash, model_version = (
        registry.functions.models(
            model_id
        ).call()
    )

    return {
        "decisionId": decision_id,
        "author": author,
        "imageHash": Web3.to_hex(image_hash),
        "modelId": model_id,
        "modelHash": Web3.to_hex(model_hash),
        "modelVersion": model_version,
        "quality": quality,
        "confidence": confidence,
        "confidencePercent": confidence / 100,
        **decode_tags(tags_mask)
    }
