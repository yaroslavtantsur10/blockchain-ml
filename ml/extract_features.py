import hashlib
import json
import time
from pathlib import Path

import numpy as np
import pandas as pd

from features import load_image, extract_features

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data" / "processed"
REPORT = ROOT / "reports" / "lr3" / "data"

manifest = pd.read_csv(DATA / "manifest.csv")

rows = []
started = time.perf_counter()

print(f"Extracting features: {len(manifest)} images")

for index, record in enumerate(
    manifest.to_dict("records"), 1
):
    path = ROOT / record["image_path"]
    image = load_image(path)
    features = extract_features(image)

    rows.append({
        "image_hash": record["image_hash"],
        "split": record["split"],
        "category": record["category"],
        "category_id": record["category_id"],
        **features
    })

    if index % 1000 == 0:
        print(
            f"Processed {index}/{len(manifest)}",
            flush=True
        )

df = pd.DataFrame(rows)

metadata = [
    "image_hash", "split", "category", "category_id"
]

feature_columns = [
    column for column in df.columns
    if column not in metadata
]

assert len(df) == len(manifest)
assert df["image_hash"].is_unique
assert not df.isna().any().any()
assert np.isfinite(df[feature_columns].to_numpy()).all()

output = DATA / "features.csv"
df.to_csv(output, index=False)

summary = {
    "images": len(df),
    "feature_count": len(feature_columns),
    "image_size": [128, 128],
    "missing_values": int(df.isna().sum().sum()),
    "split_counts": df["split"].value_counts().to_dict(),
    "processing_seconds": round(
        time.perf_counter() - started, 3
    ),
    "features_sha256": hashlib.sha256(
        output.read_bytes()
    ).hexdigest(),
    "feature_columns": feature_columns,
    "validation_passed": True
}

(REPORT / "feature_summary.json").write_text(
    json.dumps(summary, indent=2),
    encoding="utf-8"
)

print("\nFEATURE EXTRACTION SUMMARY")
print("Images:", len(df))
print("Features:", len(feature_columns))
print("Missing values:", summary["missing_values"])
print("Processing seconds:", summary["processing_seconds"])
print(df["split"].value_counts().to_string())
print("\nFEATURE EXTRACTION PASSED")
