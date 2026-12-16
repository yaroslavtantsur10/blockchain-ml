import json
import sqlite3
import sys
from pathlib import Path

from image_storage import ImageStorage

ROOT = Path(__file__).resolve().parents[1]

DB_PATH = ROOT / "data/storage/sepolia_demo.sqlite3"
IMAGE_PATH = ROOT / "data/raw/seg_pred/seg_pred/10004.jpg"

REPORT_PATH = (
    ROOT / "reports/lr2/demo/sepolia-integrity.json"
)


def main():
    if len(sys.argv) != 4:
        raise ValueError(
            "Expected on-chain hash, token ID and contract address"
        )

    expected_hash = sys.argv[1]
    token_id = sys.argv[2]
    contract_address = sys.argv[3]

    storage = ImageStorage(DB_PATH)

    original = IMAGE_PATH.read_bytes()
    local_hash = storage.save_image(IMAGE_PATH)

    assert local_hash == expected_hash, (
        "Local image differs from on-chain reference"
    )

    def update_content(content):
        with sqlite3.connect(DB_PATH) as conn:
            conn.execute(
                "UPDATE images SET content = ? WHERE image_hash = ?",
                (content, expected_hash)
            )

    update_content(original)

    print("PhotoChain Sepolia integrity verification")
    print("Network: Sepolia")
    print("Contract:", contract_address)
    print("Token ID:", token_id)
    print("Image:", IMAGE_PATH.name)
    print("Size:", len(original), "bytes")
    print("On-chain SHA-256:", expected_hash)

    genuine = storage.verify_integrity(expected_hash)

    print("\n1. ORIGINAL IMAGE")
    print("Expected:", genuine["expected_hash"])
    print("Actual:  ", genuine["actual_hash"])
    print("Valid:", genuine["valid"])

    modified = bytearray(original)
    modified[len(modified) // 2] ^= 1

    try:
        update_content(bytes(modified))

        tampered = storage.verify_integrity(expected_hash)

        print("\n2. TAMPERED IMAGE")
        print("Expected:", tampered["expected_hash"])
        print("Actual:  ", tampered["actual_hash"])
        print("Valid:", tampered["valid"])

    finally:
        update_content(original)

    restored = storage.verify_integrity(expected_hash)

    print("\n3. RESTORED IMAGE")
    print("Expected:", restored["expected_hash"])
    print("Actual:  ", restored["actual_hash"])
    print("Valid:", restored["valid"])

    assert genuine["valid"] is True
    assert tampered["valid"] is False
    assert restored["valid"] is True

    report = {
        "network": "sepolia",
        "chain_id": 11155111,
        "contract_address": contract_address,
        "token_id": token_id,
        "reference_source": "ImageNFT.getImageHash",
        "filename": IMAGE_PATH.name,
        "size_bytes": len(original),
        "storage": "SQLite BLOB",
        "algorithm": "SHA-256",
        "reference_hash": expected_hash,
        "original": genuine,
        "tampered": tampered,
        "restored": restored,
        "all_checks_passed": True
    }

    REPORT_PATH.parent.mkdir(
        parents=True, exist_ok=True
    )

    REPORT_PATH.write_text(
        json.dumps(report, indent=2),
        encoding="utf-8"
    )

    print("\nALL SEPOLIA INTEGRITY CHECKS PASSED")
    print("Report:", REPORT_PATH)


if __name__ == "__main__":
    main()