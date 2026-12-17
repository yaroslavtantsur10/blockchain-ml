import json
import logging
from pathlib import Path

from eth_account import Account
from worker import OracleWorker
from listener import EventListener

ROOT = Path(__file__).resolve().parents[1]

deployment = json.loads(
    (ROOT / "reports/lr3/oracle/local_deployment.json")
    .read_text(encoding="utf-8-sig")
)

assert deployment["chainId"] == 31337

Account.enable_unaudited_hdwallet_features()

mnemonic = " ".join(["test"] * 11 + ["junk"])

account = Account.from_mnemonic(
    mnemonic,
    account_path="m/44'/60'/0'/0/3"
)

assert account.address.lower() == deployment["accounts"]["oracle"].lower()

folder = ROOT / "data/storage/oracle"
folder.mkdir(parents=True, exist_ok=True)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(message)s",
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler(
            folder / "local_oracle.log",
            encoding="utf-8"
        )
    ]
)

worker = OracleWorker(
    rpc_url="http://127.0.0.1:8545",
    private_key=account.key.hex(),
    registry_address=deployment["contracts"]["MLRegistry"],
    model_id=deployment["modelId"],
    db_path=ROOT / "data/storage/local_photochain.sqlite3",
    chain_id=31337
)

assert worker.w3.eth.chain_id == 31337

print("LOCAL NETWORK VERIFIED", flush=True)
print("LOCAL ORACLE READY", flush=True)

listener = EventListener(
    worker,
    start_block=5,
    submit=True
)

listener.run()
