import logging

from web3 import Web3
from web3.exceptions import TransactionNotFound

LOGGER = logging.getLogger("photochain.recovery")


def recover_transaction(w3, journal, request_id):

    saved = journal.get(request_id)

    if saved is None:
        raise KeyError("Transaction not found in journal")

    tx_hash = saved["transactionHash"]
    raw_tx = saved["rawTransaction"]

    if Web3.to_hex(Web3.keccak(raw_tx)) != tx_hash:
        raise RuntimeError("Signed transaction hash mismatch")

    if saved["status"] == "reverted":
        raise RuntimeError("Previous transaction reverted")

    try:
        receipt = w3.eth.get_transaction_receipt(tx_hash)

    except TransactionNotFound:

        try:
            w3.eth.get_transaction(tx_hash)

        except TransactionNotFound:

            LOGGER.info(
                "Broadcasting saved transaction request=%s tx=%s",
                request_id,
                tx_hash
            )

            try:
                sent_hash = w3.eth.send_raw_transaction(raw_tx)

            except Exception:
                # The RPC may have accepted the transaction
                # before the connection failed.
                w3.eth.get_transaction(tx_hash)

            else:
                if Web3.to_hex(sent_hash) != tx_hash:
                    raise RuntimeError("Broadcast hash mismatch")

        journal.update(request_id, "submitted")

        receipt = w3.eth.wait_for_transaction_receipt(
            tx_hash,
            timeout=180
        )

    if receipt.status != 1:

        journal.update(request_id, "reverted")

        raise RuntimeError("Decision transaction reverted")

    return receipt
