import json
import sqlite3
from pathlib import Path

from image_storage import ImageStorage


ROOT = Path(__file__).resolve().parents[1]

DB_PATH = ROOT / "data/storage/integrity_demo.sqlite3"

IMAGE_PATH = (
    ROOT / "data/raw/seg_pred/seg_pred/10004.jpg"
)

REPORT_PATH = (
    ROOT / "reports/lr2/integrity/integrity_results.json"
)


def main():
    storage = ImageStorage(DB_PATH)

    original = IMAGE_PATH.read_bytes()
    image_hash = storage.save_image(IMAGE_PATH)

    # Restore original bytes before each demonstration.
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute(
            "UPDATE images SET content = ? WHERE image_hash = ?",
            (original, image_hash)
        )

    print("PhotoChain integrity verification")
    print("Image:", IMAGE_PATH.name)
    print("Size:", len(original), "bytes")
    print("SHA-256:", image_hash)

    genuine = storage.verify_integrity(image_hash)

    print("\n1. ORIGINAL IMAGE")
    print("Expected:", genuine["expected_hash"])
    print("Actual:  ", genuine["actual_hash"])
    print("Valid:", genuine["valid"])

    modified = bytearray(original)
    modified[len(modified) // 2] ^= 1

    try:
        with sqlite3.connect(DB_PATH) as conn:
            conn.execute(
                "UPDATE images SET content = ? WHERE image_hash = ?",
                (bytes(modified), image_hash)
            )

        tampered = storage.verify_integrity(image_hash)

        print("\n2. TAMPERED IMAGE")
        print("Expected:", tampered["expected_hash"])
        print("Actual:  ", tampered["actual_hash"])
        print("Valid:", tampered["valid"])

    finally:
        with sqlite3.connect(DB_PATH) as conn:
            conn.execute(
                "UPDATE images SET content = ? WHERE image_hash = ?",
                (original, image_hash)
            )

    restored = storage.verify_integrity(image_hash)

    print("\n3. RESTORED IMAGE")
    print("Expected:", restored["expected_hash"])
    print("Actual:  ", restored["actual_hash"])
    print("Valid:", restored["valid"])

    assert genuine["valid"] is True
    assert tampered["valid"] is False
    assert restored["valid"] is True

    report = {
        "filename": IMAGE_PATH.name,
        "size_bytes": len(original),
        "algorithm": "SHA-256",
        "reference_hash": image_hash,
        "original": genuine,
        "tampered": tampered,
        "restored": restored,
        "all_checks_passed": True
    }

    REPORT_PATH.parent.mkdir(parents=True, exist_ok=True)

    REPORT_PATH.write_text(
        json.dumps(report, indent=2),
        encoding="utf-8"
    )

    print("\nALL INTEGRITY CHECKS PASSED")
    print("Report:", REPORT_PATH)


if __name__ == "__main__":
    main()