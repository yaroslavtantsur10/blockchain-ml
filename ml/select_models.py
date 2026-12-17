import csv
import json
import math
import hashlib
import argparse
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REPORT = ROOT / "reports/lr3/models"

parser = argparse.ArgumentParser()
parser.add_argument("--write", action="store_true")
args = parser.parse_args()

candidates = {}

for filename in [
    "baseline_metrics.csv",
    "rf_metrics.csv",
    "cnn_metrics.csv",
    "rf_quality_tuning.csv"
]:
    with (REPORT / filename).open(
        encoding="utf-8-sig",
        newline=""
    ) as file:
        for row in csv.DictReader(file):
            assert row["evaluation_split"] == "validation"
            assert str(row.get("test_evaluated", "")).lower() != "true"
            candidates[row["model"]] = row

for name in [
    "cnn_tuned_category",
    "cnn_tuned_tags"
]:
    row = json.loads(
        (REPORT / f"{name}_metrics.json")
        .read_text(encoding="utf-8-sig")
    )

    assert row["evaluation_split"] == "validation"
    assert row["test_evaluated"] is False

    candidates[name] = row

groups = {
    "category": [
        "baseline_category",
        "rf_category",
        "cnn_category",
        "cnn_tuned_category"
    ],
    "tags": [
        "baseline_tags",
        "rf_tags",
        "cnn_tags",
        "cnn_tuned_tags"
    ],
    "quality": [
        "baseline_quality",
        "rf_quality",
        "cnn_quality",
        "rf_quality_n100_d15",
        "rf_quality_n150_d30"
    ]
}

selection = {
    "random_state": 42,
    "selection_split": "validation",
    "test_evaluated": False
}

assert len(candidates) == 13

for task, names in groups.items():

    metric = "mae" if task == "quality" else "macro_f1"

    scores = {
        name: float(candidates[name][metric])
        for name in names
    }

    assert all(
        math.isfinite(value)
        for value in scores.values()
    )

    print("\nTASK:", task)
    print("METRIC:", metric)

    for name, value in scores.items():
        print(name, ":", round(value, 6))

    if task == "quality":
        best = min(scores, key=scores.get)
    else:
        best = max(scores, key=scores.get)

    extension = (
        ".pt" if best.startswith("cnn_")
        else ".joblib"
    )

    relative = f"ml/models/{best}{extension}"
    path = ROOT / relative

    assert path.is_file()

    item = {
        "model": best,
        "file": relative,
        "selection_metric": metric,
        "validation_score": scores[best]
    }

    if task == "tags":
        item["threshold"] = 0.5

    item["sha256"] = hashlib.sha256(
        path.read_bytes()
    ).hexdigest()

    item["size_bytes"] = path.stat().st_size

    selection[task] = item

    print("SELECTED:", best)

output = REPORT / "selected_models.json"

if args.write:
    output.write_text(
        json.dumps(selection, indent=2),
        encoding="utf-8"
    )
    print("\nMODEL SELECTION SAVED")

else:
    existing = json.loads(
        output.read_text(encoding="utf-8-sig")
    )

    for task in groups:
        for key in ["model", "file", "sha256", "size_bytes"]:
            assert selection[task][key] == existing[task][key]

        assert math.isclose(
            selection[task]["validation_score"],
            existing[task]["validation_score"],
            rel_tol=1e-12
        )

    print("\nEXISTING MODEL SELECTION VERIFIED")
    print("NO FILES MODIFIED")

print("CANDIDATES:", len(candidates))
print("VALIDATION-ONLY SELECTION PASSED")
