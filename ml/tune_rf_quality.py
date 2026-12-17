import json
import time
from pathlib import Path

import joblib
import numpy as np
import pandas as pd

from scipy.stats import spearmanr
from sklearn.ensemble import RandomForestRegressor
from sklearn.metrics import (
    mean_absolute_error,
    mean_squared_error
)

ROOT = Path(__file__).resolve().parents[1]
MODELS = ROOT / "ml/models"
REPORT = ROOT / "reports/lr3/models"

SEED = 42

df = pd.read_csv(
    ROOT / "data/processed/quality_features.csv"
)

metadata = [
    "image_hash", "image_path", "split",
    "category", "distortion", "severity",
    "quality_target", "seed"
]

features = [
    c for c in df.columns
    if c not in metadata
]

assert len(features) == 157

train = df[df["split"] == "train"]
val = df[df["split"] == "validation"]

assert len(train) == 28800
assert len(val) == 9600

assert set(train["image_hash"]).isdisjoint(
    val["image_hash"]
)

X_train = train[features]
y_train = train["quality_target"]

X_val = val[features]
y_val = val["quality_target"]

assert np.isfinite(X_train.to_numpy()).all()
assert np.isfinite(X_val.to_numpy()).all()

results = []

original = pd.read_csv(
    REPORT / "rf_metrics.csv"
)

original = original[
    original["model"] == "rf_quality"
].iloc[0]

results.append({
    "model": "rf_quality",
    "n_estimators": 100,
    "max_depth": 20,
    "min_samples_leaf": 2,
    "max_features": 0.5,
    "mae": float(original["mae"]),
    "rmse": float(original["rmse"]),
    "spearman": float(original["spearman"]),
    "training_seconds":
        float(original["training_seconds"]),
    "prediction_seconds":
        float(original["prediction_seconds"]),
    "model_size_bytes":
        int(original["model_size_bytes"]),
    "evaluation_split": "validation"
})

for trees, depth in [(100, 15), (150, 30)]:

    name = f"rf_quality_n{trees}_d{depth}"

    print("\nTRAINING:", name, flush=True)

    model = RandomForestRegressor(
        n_estimators=trees,
        max_depth=depth,
        min_samples_leaf=2,
        max_features=0.5,
        random_state=SEED,
        n_jobs=4
    )

    started = time.perf_counter()

    model.fit(X_train, y_train)

    training_seconds = (
        time.perf_counter() - started
    )

    started = time.perf_counter()

    pred = np.clip(
        model.predict(X_val), 0, 100
    )

    prediction_seconds = (
        time.perf_counter() - started
    )

    path = MODELS / f"{name}.joblib"

    joblib.dump(model, path, compress=3)

    restored = joblib.load(path)

    assert np.allclose(
        pred,
        np.clip(restored.predict(X_val), 0, 100)
    )

    info = {
        "model": name,
        "n_estimators": trees,
        "max_depth": depth,
        "min_samples_leaf": 2,
        "max_features": 0.5,
        "random_state": SEED,
        "training_samples": len(train),
        "validation_samples": len(val),
        "mae": float(
            mean_absolute_error(y_val, pred)
        ),
        "rmse": float(np.sqrt(
            mean_squared_error(y_val, pred)
        )),
        "spearman": float(
            spearmanr(y_val, pred).statistic
        ),
        "training_seconds": training_seconds,
        "prediction_seconds": prediction_seconds,
        "prediction_ms_per_image":
            prediction_seconds / len(val) * 1000,
        "model_size_bytes": path.stat().st_size,
        "serialization_check_passed": True,
        "evaluation_split": "validation",
        "target_source": "synthetic_relative_quality",
        "test_evaluated": False
    }

    predictions = val[[
        "image_hash",
        "distortion",
        "severity",
        "quality_target"
    ]].copy()

    predictions["predicted_quality"] = pred

    predictions.to_csv(
        REPORT / f"{name}_predictions.csv",
        index=False
    )

    (REPORT / f"{name}_metrics.json").write_text(
        json.dumps(info, indent=2, allow_nan=False),
        encoding="utf-8"
    )

    results.append(info)

    pd.DataFrame(results).to_csv(
        REPORT / "rf_quality_tuning.csv",
        index=False
    )

    print(json.dumps(info, indent=2))

best = min(results, key=lambda x: x["mae"])

summary = {
    "selection_metric": "mae",
    "evaluation_split": "validation",
    "test_evaluated": False,
    "best_model": best["model"],
    "best_mae": best["mae"],
    "results": results
}

(REPORT / "rf_quality_tuning.json").write_text(
    json.dumps(summary, indent=2, allow_nan=False),
    encoding="utf-8"
)

print("\nBEST QUALITY MODEL:", best["model"])
print("BEST MAE:", best["mae"])
print("RF QUALITY TUNING PASSED")
