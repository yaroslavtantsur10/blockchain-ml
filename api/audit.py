from web3 import Web3

from api import config

from api.blockchain import (
    check_network,
    get_contract
)


def get_image_audit(image_hash):

    w3 = check_network()

    registry = get_contract("MLRegistry")
    nft = get_contract("ImageNFT")
    market = get_contract("Marketplace")

    latest = w3.eth.block_number

    if config.CHAIN_ID == 31337:
        start = 0
    else:
        start = 12351000

    events = []

    def collect(event, filters):

        result = []

        for first in range(start, latest + 1, 2000):

            last = min(first + 1999, latest)

            result.extend(
                event.get_logs(
                    from_block=first,
                    to_block=last,
                    argument_filters=filters
                )
            )

        return result

    def normalize(value):

        if isinstance(value, bytes):
            return Web3.to_hex(value)

        if isinstance(value, int):
            return str(value) if value > 2**53 - 1 else value

        return value

    def add_event(event):

        tx_hash = Web3.to_hex(
            event["transactionHash"]
        )

        events.append({
            "event": event["event"],
            "contractAddress": event["address"],
            "blockNumber": event["blockNumber"],
            "logIndex": event["logIndex"],
            "transactionHash": tx_hash,
            "transactionUrl": (
                f"{config.EXPLORER_URL}/tx/{tx_hash}"
                if config.EXPLORER_URL
                else None
            ),
            "data": {
                key: normalize(value)
                for key, value in event["args"].items()
            }
        })

    requests = collect(
        registry.events.AnalysisRequested(),
        {"imageHash": image_hash}
    )

    for event in requests:

        add_event(event)

        request_id = event["args"]["requestId"]

        decisions = collect(
            registry.events.DecisionRecorded(),
            {"requestId": request_id}
        )

        for decision in decisions:
            add_event(decision)

    minted = collect(
        nft.events.ImageMinted(),
        {"imageHash": image_hash}
    )

    for event in minted:

        add_event(event)

        token_id = event["args"]["tokenId"]

        listings = collect(
            market.events.ListingCreated(),
            {"tokenId": token_id}
        )

        for listing in listings:

            add_event(listing)

            listing_id = listing["args"]["listingId"]

            for event_type in [
                market.events.ListingSold(),
                market.events.ListingCancelled(),
                market.events.ListingExpired()
            ]:

                for item in collect(
                    event_type,
                    {"listingId": listing_id}
                ):
                    add_event(item)

    events.sort(
        key=lambda item: (
            item["blockNumber"],
            item["logIndex"]
        )
    )

    return {
        "imageHash": image_hash,
        "chainId": config.CHAIN_ID,
        "source": "blockchain",
        "fromBlock": start,
        "toBlock": latest,
        "total": len(events),
        "events": events
    }
