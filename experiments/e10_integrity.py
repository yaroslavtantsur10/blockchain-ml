import json
import sqlite3
import sys
import tempfile
from contextlib import closing
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from storage.image_storage import ImageStorage

IMAGE = (
    ROOT / "data/raw/seg_test/seg_test/buildings/20057.jpg"
)

OUT = ROOT / "reports/lr4/security"

original = IMAGE.read_bytes()

if not original:
    raise RuntimeError("Image is empty")

results = []

for run in range(1, 6):

    with tempfile.TemporaryDirectory(
        prefix="photochain_e10_"
    ) as folder:

        db_path = Path(folder) / "test.sqlite3"
        storage = ImageStorage(db_path)

        image_hash = storage.save_bytes(
            original, IMAGE.name
        )

        before = storage.verify_integrity(image_hash)

        damaged = bytearray(original)
        index = (run * len(damaged)) // 6
        damaged[index] ^= 1

        with closing(sqlite3.connect(db_path)) as conn, conn:
            changed = conn.execute(
                "UPDATE images SET content = ? "
                "WHERE image_hash = ?",
                (bytes(damaged), image_hash)
            ).rowcount

        if changed != 1:
            raise RuntimeError("Test image not found")

        after_damage = storage.verify_integrity(image_hash)

        with closing(sqlite3.connect(db_path)) as conn, conn:
            conn.execute(
                "UPDATE images SET content = ? "
                "WHERE image_hash = ?",
                (original, image_hash)
            )

        restored = storage.verify_integrity(image_hash)

        passed = (
            before["valid"]
            and not after_damage["valid"]
            and restored["valid"]
            and storage.get_image(image_hash) == original
        )

        results.append({
            "run": run,
            "changed_byte_index": index,
            "original_valid": before["valid"],
            "tampering_detected": not after_damage["valid"],
            "restored_valid": restored["valid"],
            "passed": passed
        })

        print(
            f"Run {run}/5:",
            "PASSED" if passed else "FAILED"
        )

OUT.mkdir(parents=True, exist_ok=True)

report = {
    "scenario": "one-byte image modification",
    "method": "ImageStorage.verify_integrity",
    "runs": results,
    "passed": sum(item["passed"] for item in results),
    "total": len(results),
    "all_passed": all(item["passed"] for item in results)
}

path = OUT / "e10_integrity.json"

path.write_text(
    json.dumps(report, indent=2),
    encoding="utf-8"
)

print("Results:", path)
print("Checks:", report["passed"], "/", report["total"])

if not report["all_passed"]:
    raise RuntimeError("One or more checks failed")

print("E10 INTEGRITY TEST COMPLETED")
