import json
import logging
import os
import sys
import time
from pathlib import Path

from dotenv import load_dotenv
from web3 import Web3
from transaction_journal import TransactionJournal
from transaction_recovery import recover_transaction

ROOT = Path(__file__).resolve().parents[1]

sys.path.insert(0, str(ROOT / "ml"))
sys.path.insert(0, str(ROOT))

from inference import PhotoChainML
from storage.image_storage import ImageStorage

load_dotenv(ROOT / ".env")

LOGGER = logging.getLogger("photochain.oracle")

ABI = [
    {
        "type": "function",
        "name": "oracle",
        "stateMutability": "view",
        "inputs": [],
        "outputs": [{"type": "address"}]
    },
    {
        "type": "function",
        "name": "models",
        "stateMutability": "view",
        "inputs": [{"type": "uint256"}],
        "outputs": [
            {"name": "modelHash", "type": "bytes32"},
            {"name": "version", "type": "string"}
        ]
    },
    {
        "type": "function",
        "name": "requests",
        "stateMutability": "view",
        "inputs": [{"type": "uint256"}],
        "outputs": [
            {"name": "author", "type": "address"},
            {"name": "imageHash", "type": "bytes32"},
            {"name": "decisionId", "type": "uint256"}
        ]
    },
    {
        "type": "function",
        "name": "submitDecision",
        "stateMutability": "nonpayable",
        "inputs": [
            {"name": "requestId", "type": "uint256"},
            {"name": "imageHash", "type": "bytes32"},
            {"name": "modelId", "type": "uint256"},
            {"name": "tagsMask", "type": "uint256"},
            {"name": "quality", "type": "uint8"},
            {"name": "confidence", "type": "uint16"}
        ],
        "outputs": [{"type": "uint256"}]
    },
    {
        "type": "event",
        "name": "AnalysisRequested",
        "anonymous": False,
        "inputs": [
            {
                "name": "requestId",
                "type": "uint256",
                "indexed": True
            },
            {
                "name": "author",
                "type": "address",
                "indexed": True
            },
            {
                "name": "imageHash",
                "type": "bytes32",
                "indexed": True
            }
        ]
    },
    {
        "type": "function",
        "name": "getDecision",
        "stateMutability": "view",
        "inputs": [{"type": "uint256"}],
        "outputs": [
            {
                "type": "tuple",
                "components": [
                    {"name": "author", "type": "address"},
                    {"name": "quality", "type": "uint8"},
                    {"name": "confidence", "type": "uint16"},
                    {"name": "imageHash", "type": "bytes32"},
                    {"name": "modelId", "type": "uint256"},
                    {"name": "tagsMask", "type": "uint256"}
                ]
            }
        ]
    }
]


class OracleWorker:

    def __init__(
        self,
        rpc_url,
        private_key,
        registry_address,
        model_id,
        db_path,
        chain_id
    ):

        self.w3 = Web3(
            Web3.HTTPProvider(
                rpc_url,
                request_kwargs={"timeout": 30}
            )
        )

        if not self.w3.is_connected():
            raise RuntimeError("RPC connection failed")

        if self.w3.eth.chain_id != chain_id:
            raise RuntimeError("Wrong blockchain network")

        self.chain_id = chain_id

        self.account = self.w3.eth.account.from_key(
            private_key
        )

        self.registry = self.w3.eth.contract(
            address=Web3.to_checksum_address(
                registry_address
            ),
            abi=ABI
        )

        if not self.w3.eth.get_code(self.registry.address):
            raise RuntimeError("Registry not deployed")

        authorized = self.registry.functions.oracle().call()

        if authorized.lower() != self.account.address.lower():
            raise RuntimeError("Unauthorized oracle account")

        self.model_id = int(model_id)
        self.storage = ImageStorage(db_path)

        journal_path = Path(db_path).parent / "oracle" / (
            f"transactions-{chain_id}-"
            f"{self.registry.address.lower()}.sqlite3"
        )

        self.journal = TransactionJournal(journal_path)
        self.engine = PhotoChainML()

        self.verify_model()

        LOGGER.info(
            "Oracle initialized chain=%s model=%s version=%s",
            self.chain_id,
            self.model_id,
            self.engine.version
        )

    def verify_model(self):

        model_hash, version = (
            self.registry.functions.models(
                self.model_id
            ).call()
        )

        if Web3.to_hex(model_hash) != self.engine.model_hash:
            raise RuntimeError("On-chain model hash mismatch")

        if version != self.engine.version:
            raise RuntimeError("On-chain model version mismatch")

    def process_request(self, request_id, dry_run=True):

        started = time.perf_counter()

        request_id = int(request_id)

        author, raw_hash, decision_id = (
            self.registry.functions.requests(
                request_id
            ).call()
        )

        if int(author, 16) == 0:
            raise ValueError("Unknown analysis request")

        image_hash = Web3.to_hex(raw_hash)

        if not dry_run:

            saved = self.journal.get(request_id)

            if saved is not None:

                receipt = recover_transaction(
                    self.w3,
                    self.journal,
                    request_id
                )

                return self.finalize_transaction(
                    request_id,
                    saved["report"],
                    receipt,
                    started
                )

        if decision_id != 0:

            LOGGER.info(
                "Request %s already processed decision=%s",
                request_id,
                decision_id
            )

            return {
                "requestId": request_id,
                "decisionId": decision_id,
                "status": "already_processed"
            }

        self.verify_model()

        content = self.storage.get_image(image_hash)

        if self.storage.calculate_hash(content) != image_hash:
            raise ValueError("Image integrity check failed")

        result = self.engine.analyze_bytes(content)

        if result["imageHash"] != image_hash:
            raise RuntimeError("Prediction image hash mismatch")

        if result["modelHash"] != self.engine.model_hash:
            raise RuntimeError("Prediction model hash mismatch")

        if result["isStub"]:
            raise RuntimeError("Stub prediction rejected")

        function = self.registry.functions.submitDecision(
            request_id,
            raw_hash,
            self.model_id,
            result["tagsMask"],
            result["quality"],
            result["confidence"]
        )

        gas = function.estimate_gas({
            "from": self.account.address
        })

        report = {
            "requestId": request_id,
            "author": author,
            "modelId": self.model_id,
            "prediction": result,
            "estimatedGas": gas,
            "status": "dry_run"
        }

        if dry_run:
            return report

        unfinished = self.journal.unfinished_requests()

        if unfinished:
            raise RuntimeError(
                "Unfinished oracle transactions: "
                + str(unfinished)
            )

        transaction = function.build_transaction({
            "from": self.account.address,
            "chainId": self.chain_id,
            "nonce": self.w3.eth.get_transaction_count(
                self.account.address, "pending"
            ),
            "gas": gas * 120 // 100
        })

        signed = self.account.sign_transaction(
            transaction
        )

        tx_hash = Web3.to_hex(
            Web3.keccak(signed.raw_transaction)
        )

        self.journal.save(
            request_id,
            tx_hash,
            signed.raw_transaction,
            report
        )

        receipt = recover_transaction(
            self.w3,
            self.journal,
            request_id
        )

        return self.finalize_transaction(
            request_id,
            report,
            receipt,
            started
        )

    def finalize_transaction(
        self,
        request_id,
        report,
        receipt,
        started
    ):

        author = report["author"]
        result = report["prediction"]
        image_hash = result["imageHash"]
        tx_hash = receipt.transactionHash

        _, _, decision_id = (
            self.registry.functions.requests(
                request_id
            ).call()
        )

        if decision_id == 0:
            raise RuntimeError("Decision not recorded")

        decision = self.registry.functions.getDecision(
            decision_id
        ).call()

        expected = (
            author.lower(),
            result["quality"],
            result["confidence"],
            image_hash,
            self.model_id,
            result["tagsMask"]
        )

        actual = (
            decision[0].lower(),
            decision[1],
            decision[2],
            Web3.to_hex(decision[3]),
            decision[4],
            decision[5]
        )

        if actual != expected:
            raise RuntimeError("On-chain decision mismatch")

        report.update({
            "decisionId": decision_id,
            "transactionHash": Web3.to_hex(tx_hash),
            "blockNumber": receipt.blockNumber,
            "gasUsed": receipt.gasUsed,
            "status": "confirmed",
            "totalSeconds": time.perf_counter() - started
        })

        self.journal.update(
            request_id,
            "confirmed",
            report
        )

        LOGGER.info(
            "Decision verified request=%s decision=%s",
            request_id,
            decision_id
        )

        return report


def create_sepolia_worker():

    registration = json.loads(
        (
            ROOT /
            "reports/lr3/models/sepolia_registration.json"
        ).read_text(encoding="utf-8-sig")
    )

    return OracleWorker(
        rpc_url=os.environ["SEPOLIA_RPC_URL"],
        private_key=(
            os.getenv("ORACLE_PRIVATE_KEY")
            or os.environ["SEPOLIA_PRIVATE_KEY"]
        ),
        registry_address=registration["registry"],
        model_id=registration["modelId"],
        db_path=ROOT / "data/storage/photochain.sqlite3",
        chain_id=11155111
    )
