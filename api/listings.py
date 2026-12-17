from web3 import Web3

from api.blockchain import (
    check_network,
    get_contract,
    decode_tags
)


def search_listings(
    category=None,
    tag=None,
    min_quality=0,
    limit=20,
    offset=0
):

    w3 = check_network()

    market = get_contract("Marketplace")
    nft = get_contract("ImageNFT")
    registry = get_contract("MLRegistry")

    block = w3.eth.get_block("latest")

    block_number = block.number
    timestamp = block.timestamp

    def read(function):
        return function.call(
            block_identifier=block_number
        )

    next_id = read(
        market.functions.nextListingId()
    )

    items = []

    for listing_id in range(1, next_id):

        (
            token_id,
            price,
            seller,
            expires_at,
            fee_snapshot,
            state
        ) = read(
            market.functions.listings(listing_id)
        )

        if state != 1 or expires_at <= timestamp:
            continue

        decision_id = read(
            nft.functions.decisionIds(token_id)
        )

        (
            author,
            quality,
            confidence,
            image_hash,
            model_id,
            tags_mask
        ) = read(
            registry.functions.getDecision(decision_id)
        )

        decoded = decode_tags(tags_mask)

        if category and decoded["category"] != category:
            continue

        if tag and tag not in decoded["tags"]:
            continue

        if quality < min_quality:
            continue

        image_hash = Web3.to_hex(image_hash)

        items.append({
            "listingId": listing_id,
            "tokenId": token_id,
            "decisionId": decision_id,
            "seller": seller,
            "author": author,
            "priceWei": str(price),
            "priceEth": str(
                Web3.from_wei(price, "ether")
            ),
            "expiresAt": expires_at,
            "feeBps": fee_snapshot,
            "state": "active",
            "imageHash": image_hash,
            "imageUrl": f"/api/images/{image_hash}",
            "modelId": model_id,
            "quality": quality,
            "confidence": confidence,
            "confidencePercent": confidence / 100,
            **decoded
        })

    return {
        "total": len(items),
        "limit": limit,
        "offset": offset,
        "items": items[offset:offset + limit]
    }
