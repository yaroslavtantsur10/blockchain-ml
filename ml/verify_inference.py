import hashlib
import json
import time
from pathlib import Path

import numpy as np
import pandas as pd

from inference import PhotoChainML

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "reports/lr3/inference"

OUT.mkdir(parents=True, exist_ok=True)

manifest = pd.read_csv(
    ROOT / "data/processed/manifest.csv"
)

test = manifest[
    manifest["split"] == "test"
]

sample = pd.concat([
    group.sample(n=5, random_state=42)
    for _, group in test.groupby("category")
], ignore_index=True)

assert len(sample) == 30

started = time.perf_counter()

engine = PhotoChainML()

load_seconds = time.perf_counter() - started

print("DEVICE:", engine.device)
print("MODEL LOAD SECONDS:", load_seconds)

warmup = ROOT / sample.iloc[0]["image_path"]

engine.analyze_file(warmup)

rows = []

for row in sample.itertuples(index=False):

    path = ROOT / row.image_path

    started = time.perf_counter()

    result = engine.analyze_file(path)

    total_seconds = time.perf_counter() - started

    expected_hash = "0x" + hashlib.sha256(
        path.read_bytes()
    ).hexdigest()

    assert result["imageHash"] == expected_hash
    assert result["modelHash"] == engine.model_hash
    assert result["modelVersion"] == "1.0.0"
    assert result["isStub"] is False

    assert result["category"] in engine.categories
    assert set(result["tags"]).issubset(engine.tags)

    assert 0 <= result["quality"] <= 100
    assert 0 <= result["confidence"] <= 10000

    expected_mask = (
        1 << engine.categories.index(result["category"])
    )

    for tag in result["tags"]:
        expected_mask |= (
            1 << (engine.tags.index(tag) + 6)
        )

    assert result["tagsMask"] == expected_mask

    rows.append({
        "image_hash": result["imageHash"],
        "image_path": row.image_path,
        "true_category": row.category,
        "predicted_category": result["category"],
        "tags": ",".join(result["tags"]),
        "tags_mask": result["tagsMask"],
        "quality": result["quality"],
        "confidence": result["confidence"],
        "inference_seconds": result["inferenceSeconds"],
        "total_seconds": total_seconds
    })

    print(
        f"{len(rows):02d}/30",
        row.category,
        "->", result["category"],
        "| quality:", result["quality"],
        "| time:", round(total_seconds, 4),
        "s",
        flush=True
    )

df = pd.DataFrame(rows)

df.to_csv(
    OUT / "inference_benchmark.csv",
    index=False
)

negative_checks = {}

for name, data in [
    ("empty_image", b""),
    ("invalid_image", b"not an image")
]:

    try:
        engine.analyze_bytes(data)

    except (ValueError, OSError):
        negative_checks[name] = True

    else:
        raise AssertionError(
            f"Invalid input accepted: {name}"
        )

first = engine.analyze_file(warmup)
second = engine.analyze_file(warmup)

for key in [
    "imageHash", "category", "tags",
    "tagsMask", "quality", "confidence"
]:
    assert first[key] == second[key]

seconds = df["total_seconds"].to_numpy()

summary = {
    "model_version": engine.version,
    "model_hash": engine.model_hash,
    "device": str(engine.device),
    "samples": len(df),
    "model_load_seconds": load_seconds,
    "warmup_performed": True,
    "mean_seconds": float(seconds.mean()),
    "median_seconds": float(np.median(seconds)),
    "p95_seconds": float(np.percentile(seconds, 95)),
    "max_seconds": float(seconds.max()),
    "min_seconds": float(seconds.min()),
    "nfr05_limit_seconds": 2.0,
    "nfr05_passed_on_sample": bool(
        seconds.max() <= 2.0
    ),
    "negative_checks": negative_checks,
    "repeat_prediction_passed": True,
    "contract_format_validated": True,
    "retraining_performed": False
}

(OUT / "inference_summary.json").write_text(
    json.dumps(summary, indent=2, allow_nan=False),
    encoding="utf-8"
)

(OUT / "example_prediction.json").write_text(
    json.dumps(first, indent=2, allow_nan=False),
    encoding="utf-8"
)

print(json.dumps(summary, indent=2))

print("ALL 30 INFERENCE CHECKS PASSED")
print("NEGATIVE INPUT CHECKS PASSED")
print("REPEAT PREDICTION PASSED")
print("REAL ML INFERENCE PASSED")
