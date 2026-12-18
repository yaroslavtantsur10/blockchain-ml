import os
import json

from pathlib import Path
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]

load_dotenv(ROOT / ".env")

NETWORK = os.getenv(
    "PHOTOCHAIN_NETWORK", "localhost"
).lower()

if NETWORK == "localhost":

    deployment = json.loads(
        (
            ROOT /
            os.getenv("PHOTOCHAIN_LOCAL_DEPLOYMENT", "reports/lr3/oracle/local_deployment.json")
        ).read_text(encoding="utf-8-sig")
    )

    CHAIN_ID = 31337

    RPC_URL = "http://127.0.0.1:8545"

    CONTRACTS = deployment["contracts"]

    MODEL_ID = deployment["modelId"]

    DB_PATH = (
        ROOT / os.getenv("PHOTOCHAIN_LOCAL_DB", "data/storage/local_photochain.sqlite3")
    )

    EXPLORER_URL = None

elif NETWORK == "sepolia":

    CHAIN_ID = 11155111

    RPC_URL = os.environ["SEPOLIA_RPC_URL"]

    CONTRACTS = {
        "MLRegistry": "0x31Aad3417e26CfD8ebD5E81149d7c7B4eE6cC822",
        "ImageNFT": "0x8B3D322FEb67dB339DbA5040316FA7f4498c143a",
        "Marketplace": "0x7C2dCD2E96488A2282c974f70ac1c6Df32be4D74"
    }

    MODEL_ID = 2

    DB_PATH = (
        ROOT / "data/storage/photochain.sqlite3"
    )

    EXPLORER_URL = "https://sepolia.etherscan.io"

else:

    raise ValueError("Unsupported PhotoChain network")

MAX_IMAGE_BYTES = 20 * 1024 * 1024

MAX_IMAGE_PIXELS = 25_000_000

ALLOWED_FORMATS = {
    "JPEG": "image/jpeg",
    "PNG": "image/png",
    "WEBP": "image/webp"
}

CATEGORIES = [
    "buildings",
    "forest",
    "glacier",
    "mountain",
    "sea",
    "street"
]

TAGS = [
    "water",
    "vegetation",
    "snow_ice",
    "sky",
    "architecture",
    "road",
    "rocks",
    "urban"
]

JOURNAL_PATH = (
    ROOT / "data/storage/oracle" /
    f"transactions-{CHAIN_ID}-{CONTRACTS['MLRegistry'].lower()}.sqlite3"
)
