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
        start = 12350931

    events = []

    def first_block(begin, predicate):

        left = begin
        right = latest

        if not predicate(right):
            raise ValueError("Historical record not found")

        while left < right:

            middle = (left + right) // 2

            if predicate(middle):
                right = middle
            else:
                left = middle + 1

        return left

    def read_event(event, filters, block):

        logs = event.get_logs(
            from_block=block,
            to_block=block,
            argument_filters=filters
        )

        if len(logs) != 1:
            raise ValueError("Expected exactly one event")

        return logs

    def collect_sepolia(event, filters):

        name = event.event_name

        definitions = {
            "AnalysisRequested": (
                registry.functions.nextRequestId,
                "requestId",
                12350931
            ),
            "DecisionRecorded": (
                registry.functions.nextDecisionId,
                "decisionId",
                12350931
            ),
            "ImageMinted": (
                nft.functions.nextTokenId,
                "tokenId",
                12350933
            ),
            "ListingCreated": (
                market.functions.nextListingId,
                "listingId",
                12350935
            )
        }

        if name in definitions:

            counter, id_key, begin = definitions[name]

            result = []

            count = counter().call(
                block_identifier=latest
            )

            for record_id in range(1, count):

                block = first_block(
                    begin,
                    lambda b: counter().call(
                        block_identifier=b
                    ) > record_id
                )

                logs = read_event(
                    event,
                    {id_key: record_id},
                    block
                )

                for log in logs:

                    matches = all(
                        str(normalize(log["args"][key])).lower()
                        == str(value).lower()
                        for key, value in filters.items()
                    )

                    if matches:
                        result.append(log)

            return result

        states = {
            "ListingSold": 2,
            "ListingCancelled": 3,
            "ListingExpired": 4
        }

        listing_id = filters["listingId"]
        expected = states[name]

        def listing_state(block):

            return market.functions.listings(
                listing_id
            ).call(block_identifier=block)[5]

        if listing_state(latest) != expected:
            return []

        block = first_block(
            12350935,
            lambda b: listing_state(b) == expected
        )

        return read_event(event, filters, block)

    def collect(event, filters):

        if config.CHAIN_ID == 11155111:
            return collect_sepolia(event, filters)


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
