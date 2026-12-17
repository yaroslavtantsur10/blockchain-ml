import hashlib
import json
from pathlib import Path
from collections import Counter

import pandas as pd
from PIL import Image, ImageOps
from sklearn.model_selection import train_test_split

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
PROCESSED = ROOT / "data" / "processed"
REPORT = ROOT / "reports" / "lr3" / "data"

SEED = 42
CLASSES = ["buildings", "forest", "glacier",
           "mountain", "sea", "street"]

PROCESSED.mkdir(parents=True, exist_ok=True)
REPORT.mkdir(parents=True, exist_ok=True)

rows = []
invalid = []
excluded = []

for source in ["seg_train", "seg_test"]:
    folder = RAW / source / source
    if not folder.is_dir():
        raise FileNotFoundError(folder)

    files = sorted(folder.rglob("*.jpg"))
    print(f"Scanning {source}: {len(files)} images", flush=True)

    for index, path in enumerate(files, 1):
        relative = path.relative_to(ROOT).as_posix()

        try:
            category = path.parent.name
            if category not in CLASSES:
                raise ValueError("Unknown category")

            file_hash = hashlib.sha256(path.read_bytes()).hexdigest()

            with Image.open(path) as original:
                image = ImageOps.exif_transpose(original).convert("RGB")
                width, height = image.size

                pixel_hash = hashlib.sha256(
                    f"{width}x{height}:".encode() + image.tobytes()
                ).hexdigest()

            rows.append({
                "image_path": relative,
                "image_hash": file_hash,
                "pixel_hash": pixel_hash,
                "category": category,
                "category_id": CLASSES.index(category),
                "width": width,
                "height": height,
                "source": source
            })

        except Exception as error:
            invalid.append({
                "image_path": relative,
                "error": str(error)
            })

        if index % 1000 == 0:
            print(f"  Checked {index}/{len(files)}", flush=True)

df = pd.DataFrame(rows)
assert not df.empty, "No valid images"

valid_rows = []

for _, group in df.groupby("pixel_hash", sort=True):
    if group["category"].nunique() > 1:
        for record in group.to_dict("records"):
            excluded.append({
                **record,
                "reason": "conflicting_labels"
            })
        continue

    group = group.sort_values(
        ["source", "image_path"],
        ascending=[True, True]
    )

    # Keep official test images in preference to training copies.
    records = group.to_dict("records")
    valid_rows.append(records[0])

    for record in records[1:]:
        excluded.append({
            **record,
            "reason": "duplicate_pixels"
        })

clean = pd.DataFrame(valid_rows)

train_pool = clean[clean["source"] == "seg_train"].copy()
test = clean[clean["source"] == "seg_test"].copy()

train, val = train_test_split(
    train_pool,
    test_size=0.20,
    random_state=SEED,
    stratify=train_pool["category"]
)

train = train.assign(split="train")
val = val.assign(split="validation")
test = test.assign(split="test")

manifest = pd.concat(
    [train, val, test],
    ignore_index=True
).sort_values(["split", "category", "image_path"])

overlaps = {}

for column in ["image_hash", "pixel_hash"]:
    for name_a, name_b, a, b in [
        ("train", "validation", train, val),
        ("train", "test", train, test),
        ("validation", "test", val, test)
    ]:
        key = f"{column}_{name_a}_{name_b}"
        overlaps[key] = len(set(a[column]) & set(b[column]))

assert all(value == 0 for value in overlaps.values()), "Data leakage"
assert manifest["pixel_hash"].is_unique

for part in [train, val, test]:
    assert set(part["category"]) == set(CLASSES)

manifest.to_csv(PROCESSED / "manifest.csv", index=False)

pd.DataFrame(
    invalid,
    columns=["image_path", "error"]
).to_csv(REPORT / "invalid_images.csv", index=False)

pd.DataFrame(
    excluded,
    columns=list(df.columns) + ["reason"]
).to_csv(REPORT / "excluded_images.csv", index=False)

counts = pd.crosstab(
    manifest["category"],
    manifest["split"]
).reindex(
    index=CLASSES,
    columns=["train", "validation", "test"],
    fill_value=0
)

counts["total"] = counts.sum(axis=1)
counts.loc["TOTAL"] = counts.sum(axis=0)
counts.to_csv(REPORT / "split_counts.csv")

summary = {
    "random_state": SEED,
    "scanned_images": len(rows) + len(invalid),
    "valid_before_cleaning": len(rows),
    "invalid_images": len(invalid),
    "excluded_images": len(excluded),
    "exclusion_reasons": dict(
        Counter(row["reason"] for row in excluded)
    ),
    "clean_images": len(manifest),
    "train": len(train),
    "validation": len(val),
    "test": len(test),
    "hash_overlaps": overlaps,
    "leakage_check_passed": True
}

assert (
    len(manifest) + len(excluded) + len(invalid)
    == summary["scanned_images"]
)

(REPORT / "preparation_summary.json").write_text(
    json.dumps(summary, indent=2),
    encoding="utf-8"
)

print("\nSPLIT COUNTS")
print(counts.to_string())

print("\nPREPARATION SUMMARY")
print(json.dumps(summary, indent=2))

print("\nDATA PREPARATION PASSED")
