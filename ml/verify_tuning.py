import hashlib
import json
from pathlib import Path

import joblib
import pandas as pd
import torch

ROOT = Path(__file__).resolve().parents[1]
REPORT = ROOT / "reports/lr3/models"
MODELS = ROOT / "ml/models"

for name in [
    "cnn_category",
    "cnn_tags",
    "cnn_quality",
    "cnn_tuned_category",
    "cnn_tuned_tags"
]:
    checkpoint = torch.load(
        MODELS / f"{name}.pt",
        map_location="cpu",
        weights_only=True
    )

    metrics = json.loads(
        (REPORT / f"{name}_metrics.json")
        .read_text(encoding="utf-8")
    )

    history = pd.read_csv(
        REPORT / f"{name}_history.csv"
    )

    assert len(history) == 10
    assert checkpoint["epoch"] == metrics["best_epoch"]
    assert metrics["test_evaluated"] is False
    assert metrics["serialization_check_passed"]

    print(name, "| VERIFIED")

for trees, depth in [(100, 15), (150, 30)]:
    name = f"rf_quality_n{trees}_d{depth}"

    model = joblib.load(
        MODELS / f"{name}.joblib"
    )

    assert model.n_estimators == trees
    assert model.max_depth == depth
    assert model.n_features_in_ == 157
    assert len(model.estimators_) == trees

    print(name, "| VERIFIED")

selection = json.loads(
    (REPORT / "selected_models.json")
    .read_text(encoding="utf-8-sig")
)

for task in ["category", "tags", "quality"]:
    item = selection[task]
    path = ROOT / item["file"]

    assert path.is_file()

    item["sha256"] = hashlib.sha256(
        path.read_bytes()
    ).hexdigest()

    item["size_bytes"] = path.stat().st_size

    print("\nSelected:", item["model"])
    print("SHA256:", item["sha256"])
    print("Size:", item["size_bytes"])

(REPORT / "selected_models.json").write_text(
    json.dumps(selection, indent=2),
    encoding="utf-8"
)

print("\nALL TUNING ARTIFACTS VERIFIED")
print("MODEL SELECTION LOCKED")
