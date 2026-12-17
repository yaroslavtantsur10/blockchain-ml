import hashlib
import json
import time
from pathlib import Path

import numpy as np
import pandas as pd

from features import load_image, extract_features
from distortions import distort, DISTORTIONS, SCORES

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data/processed"
REPORT = ROOT / "reports/lr3/data"

SEED = 42

manifest = pd.read_csv(DATA / "manifest.csv")

samples = []

for split, per_class in [
    ("train", 300),
    ("validation", 100),
    ("test", 100)
]:
    part = manifest[manifest["split"] == split]

    for _, group in part.groupby("category"):
        samples.append(
            group.sample(
                n=per_class,
                random_state=SEED
            )
        )

sample = pd.concat(
    samples,
    ignore_index=True
)

assert len(sample) == 3000
assert sample["image_hash"].is_unique

sample.to_csv(
    DATA / "quality_sample.csv",
    index=False
)

rows = []
started = time.perf_counter()

print("Source images:", len(sample))
print("Expected samples:", len(sample) * 16)

for index, record in enumerate(
    sample.to_dict("records"), 1
):
    image = load_image(
        ROOT / record["image_path"]
    )

    variants = [
        ("original", 0, 100)
    ]

    for kind in DISTORTIONS:
        for level, score in enumerate(SCORES, 1):
            variants.append(
                (kind, level, score)
            )

    for kind, level, score in variants:
        seed = int(
            record["image_hash"][:8], 16
        ) + level

        result = distort(
            image,
            kind,
            level,
            seed
        )

        features = extract_features(result)

        rows.append({
            "image_hash": record["image_hash"],
            "image_path": record["image_path"],
            "split": record["split"],
            "category": record["category"],
            "distortion": kind,
            "severity": level,
            "quality_target": score,
            "seed": seed,
            **features
        })

    if index % 100 == 0:
        print(
            f"Processed {index}/{len(sample)} "
            f"originals; samples: {len(rows)}",
            flush=True
        )

df = pd.DataFrame(rows)

assert len(df) == 48000
assert not df.isna().any().any()

assert (
    df.groupby("image_hash")["split"]
    .nunique().max() == 1
)

assert (
    df.groupby("image_hash").size() == 16
).all()

assert not df.duplicated([
    "image_hash", "distortion", "severity"
]).any()

metadata = [
    "image_hash", "image_path", "split",
    "category", "distortion", "severity",
    "quality_target", "seed"
]

feature_columns = [
    c for c in df.columns
    if c not in metadata
]

assert len(feature_columns) == 157
assert np.isfinite(
    df[feature_columns].to_numpy()
).all()

output = DATA / "quality_features.csv"
df.to_csv(output, index=False)

counts = pd.crosstab(
    df["quality_target"],
    df["split"]
)

counts.to_csv(
    REPORT / "quality_counts.csv"
)

summary = {
    "random_state": SEED,
    "source_images": len(sample),
    "total_samples": len(df),
    "feature_count": len(feature_columns),
    "distortion_types": DISTORTIONS,
    "severity_levels": 3,
    "quality_scores": [100, 80, 60, 30],
    "target_type": "synthetic_relative_quality",
    "split_counts": df["split"].value_counts().to_dict(),
    "group_leakage_check_passed": True,
    "missing_values": int(df.isna().sum().sum()),
    "processing_seconds": round(
        time.perf_counter() - started, 3
    ),
    "dataset_sha256": hashlib.sha256(
        output.read_bytes()
    ).hexdigest()
}

(REPORT / "quality_summary.json").write_text(
    json.dumps(summary, indent=2),
    encoding="utf-8"
)

print("\nQUALITY SAMPLE COUNTS")
print(counts.to_string())

print("\nQUALITY DATASET SUMMARY")
print(json.dumps(summary, indent=2))

print("\nQUALITY DATA PREPARATION PASSED")
