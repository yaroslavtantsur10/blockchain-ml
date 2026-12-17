import json
from pathlib import Path

import pandas as pd
from sklearn.metrics import (
    f1_score,
    precision_score,
    recall_score,
    hamming_loss,
    accuracy_score
)

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data/processed"
REPORT = ROOT / "reports/lr3/data"

TAGS = [
    "water", "vegetation", "snow_ice", "sky",
    "architecture", "road", "rocks", "urban"
]

manual = pd.read_csv(REPORT / "manual_tags.csv")
sample = pd.read_csv(REPORT / "manual_sample.csv")
automatic = pd.read_csv(DATA / "tags.csv")

assert len(manual) == 30
assert manual["image_hash"].is_unique
assert manual[TAGS].isin([0, 1]).all().all()
assert set(manual["image_hash"]) == set(sample["image_hash"])

merged = manual.merge(
    automatic,
    on="image_hash",
    suffixes=("_manual", "_auto"),
    validate="one_to_one"
)

assert len(merged) == 30
assert (merged["split"] == "test").all()

y_true = merged[
    [f"{tag}_manual" for tag in TAGS]
].to_numpy()

y_pred = merged[
    [f"{tag}_auto" for tag in TAGS]
].to_numpy()

rows = []

for index, tag in enumerate(TAGS):
    true = y_true[:, index]
    pred = y_pred[:, index]

    rows.append({
        "tag": tag,
        "manual_positive": int(true.sum()),
        "automatic_positive": int(pred.sum()),
        "precision": precision_score(
            true, pred, zero_division=0
        ),
        "recall": recall_score(
            true, pred, zero_division=0
        ),
        "f1": f1_score(
            true, pred, zero_division=0
        ),
        "agreement": float((true == pred).mean())
    })

metrics = pd.DataFrame(rows)

metrics.to_csv(
    REPORT / "manual_tag_metrics.csv",
    index=False
)

merged.to_csv(
    REPORT / "manual_tag_comparison.csv",
    index=False
)

summary = {
    "manual_images": len(merged),
    "tags_per_image": len(TAGS),
    "binary_decisions": int(y_true.size),
    "micro_f1": float(f1_score(
        y_true, y_pred,
        average="micro", zero_division=0
    )),
    "macro_f1": float(f1_score(
        y_true, y_pred,
        average="macro", zero_division=0
    )),
    "hamming_loss": float(
        hamming_loss(y_true, y_pred)
    ),
    "exact_match_accuracy": float(
        accuracy_score(y_true, y_pred)
    ),
    "label_agreement": float(
        (y_true == y_pred).mean()
    ),
    "category_counts": merged[
        "category"
    ].value_counts().to_dict(),
    "unsupported_tags": [
        tag for index, tag in enumerate(TAGS)
        if y_true[:, index].sum() == 0
    ],
    "manual_validation_completed": True
}

(REPORT / "manual_validation.json").write_text(
    json.dumps(summary, indent=2),
    encoding="utf-8"
)

print("\nPER-TAG METRICS")
print(metrics.round(4).to_string(index=False))

print("\nMANUAL VALIDATION SUMMARY")
print(json.dumps(summary, indent=2))

print("\nMANUAL VALIDATION COMPLETED")
