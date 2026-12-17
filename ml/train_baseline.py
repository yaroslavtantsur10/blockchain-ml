import json
import time
from pathlib import Path

import joblib
import numpy as np
import pandas as pd

from scipy.stats import spearmanr
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.linear_model import LogisticRegression, LinearRegression
from sklearn.multiclass import OneVsRestClassifier
from sklearn.metrics import (
    accuracy_score,
    balanced_accuracy_score,
    f1_score,
    average_precision_score,
    hamming_loss,
    mean_absolute_error,
    mean_squared_error
)

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data/processed"
MODELS = ROOT / "ml/models"
REPORT = ROOT / "reports/lr3/models"

MODELS.mkdir(parents=True, exist_ok=True)
REPORT.mkdir(parents=True, exist_ok=True)

SEED = 42

TAGS = [
    "water", "vegetation", "snow_ice", "sky",
    "architecture", "road", "rocks", "urban"
]

features = pd.read_csv(DATA / "features.csv")
tags = pd.read_csv(DATA / "tags.csv")
quality = pd.read_csv(DATA / "quality_features.csv")

metadata = [
    "image_hash", "split", "category", "category_id"
]

columns = [
    c for c in features.columns
    if c not in metadata
]

assert len(columns) == 157
assert features["image_hash"].is_unique
assert tags["image_hash"].is_unique
assert set(features["image_hash"]) == set(tags["image_hash"])
assert set(columns).issubset(quality.columns)

df = features.merge(
    tags[["image_hash", *TAGS]],
    on="image_hash",
    validate="one_to_one"
)

assert len(df) == 17003
assert df[TAGS].isin([0, 1]).all().all()

train = df[df["split"] == "train"]
val = df[df["split"] == "validation"]

qtrain = quality[quality["split"] == "train"]
qval = quality[quality["split"] == "validation"]

assert len(train) == 11204
assert len(val) == 2802
assert len(qtrain) == 28800
assert len(qval) == 9600

assert set(train["image_hash"]).isdisjoint(
    val["image_hash"]
)

assert set(qtrain["image_hash"]).isdisjoint(
    qval["image_hash"]
)

X_train = train[columns].to_numpy(dtype=np.float64)
X_val = val[columns].to_numpy(dtype=np.float64)

Xq_train = qtrain[columns].to_numpy(dtype=np.float64)
Xq_val = qval[columns].to_numpy(dtype=np.float64)

for matrix in [X_train, X_val, Xq_train, Xq_val]:
    assert np.isfinite(matrix).all()

results = []


def fit_and_predict(name, model, Xtr, ytr, Xv):
    print(f"\nTRAINING: {name}", flush=True)

    started = time.perf_counter()
    model.fit(Xtr, ytr)
    training_seconds = time.perf_counter() - started

    started = time.perf_counter()
    prediction = model.predict(Xv)
    prediction_seconds = time.perf_counter() - started

    path = MODELS / f"{name}.joblib"
    joblib.dump(model, path, compress=3)

    restored = joblib.load(path)

    np.testing.assert_allclose(
        prediction,
        restored.predict(Xv)
    )

    info = {
        "model": name,
        "training_samples": len(Xtr),
        "validation_samples": len(Xv),
        "feature_count": Xtr.shape[1],
        "training_seconds": training_seconds,
        "prediction_seconds": prediction_seconds,
        "prediction_ms_per_image":
            prediction_seconds / len(Xv) * 1000,
        "model_size_bytes": path.stat().st_size,
        "serialization_check_passed": True,
        "evaluation_split": "validation"
    }

    return prediction, info


# 1. Category classification

category_model = Pipeline([
    ("scaler", StandardScaler()),
    ("classifier", LogisticRegression(
        C=1.0,
        max_iter=2000,
        random_state=SEED
    ))
])

y_train = train["category_id"].to_numpy()
y_val = val["category_id"].to_numpy()

pred, info = fit_and_predict(
    "baseline_category",
    category_model,
    X_train, y_train, X_val
)

info.update({
    "accuracy": float(accuracy_score(y_val, pred)),
    "macro_f1": float(f1_score(
        y_val, pred, average="macro"
    )),
    "balanced_accuracy": float(
        balanced_accuracy_score(y_val, pred)
    )
})

results.append(info)

pd.DataFrame({
    "image_hash": val["image_hash"],
    "true_category": y_val,
    "predicted_category": pred
}).to_csv(
    REPORT / "baseline_category_predictions.csv",
    index=False
)

print(json.dumps(info, indent=2))


# 2. Multilabel classification

tag_model = Pipeline([
    ("scaler", StandardScaler()),
    ("classifier", OneVsRestClassifier(
        LogisticRegression(
            C=1.0,
            max_iter=2000,
            random_state=SEED
        ),
        n_jobs=1
    ))
])

yt_train = train[TAGS].to_numpy()
yt_val = val[TAGS].to_numpy()

pred, info = fit_and_predict(
    "baseline_tags",
    tag_model,
    X_train, yt_train, X_val
)

prob = tag_model.predict_proba(X_val)

info.update({
    "micro_f1": float(f1_score(
        yt_val, pred,
        average="micro", zero_division=0
    )),
    "macro_f1": float(f1_score(
        yt_val, pred,
        average="macro", zero_division=0
    )),
    "mean_average_precision": float(
        average_precision_score(
            yt_val, prob, average="macro"
        )
    ),
    "hamming_loss": float(
        hamming_loss(yt_val, pred)
    ),
    "exact_match_accuracy": float(
        accuracy_score(yt_val, pred)
    ),
    "target_source": "automatic_pseudo_labels"
})

results.append(info)

tag_predictions = pd.DataFrame({
    "image_hash": val["image_hash"]
})

for i, tag in enumerate(TAGS):
    tag_predictions[f"{tag}_true"] = yt_val[:, i]
    tag_predictions[f"{tag}_pred"] = pred[:, i]
    tag_predictions[f"{tag}_prob"] = prob[:, i]

tag_predictions.to_csv(
    REPORT / "baseline_tag_predictions.csv",
    index=False
)

print(json.dumps(info, indent=2))


# 3. Technical quality regression

quality_model = Pipeline([
    ("scaler", StandardScaler()),
    ("regressor", LinearRegression())
])

yq_train = qtrain["quality_target"].to_numpy()
yq_val = qval["quality_target"].to_numpy()

pred, info = fit_and_predict(
    "baseline_quality",
    quality_model,
    Xq_train, yq_train, Xq_val
)

pred = np.clip(pred, 0, 100)

info.update({
    "mae": float(
        mean_absolute_error(yq_val, pred)
    ),
    "rmse": float(np.sqrt(
        mean_squared_error(yq_val, pred)
    )),
    "spearman": float(
        spearmanr(yq_val, pred).statistic
    ),
    "target_source": "synthetic_relative_quality",
    "predictions_clipped_to_0_100": True
})

results.append(info)

quality_predictions = qval[[
    "image_hash", "distortion",
    "severity", "quality_target"
]].copy()

quality_predictions["predicted_quality"] = pred

quality_predictions.to_csv(
    REPORT / "baseline_quality_predictions.csv",
    index=False
)

print(json.dumps(info, indent=2))


# Save results

summary = {
    "random_state": SEED,
    "feature_columns": columns,
    "tag_order": TAGS,
    "test_evaluated": False,
    "models": results
}

(REPORT / "baseline_metrics.json").write_text(
    json.dumps(summary, indent=2, allow_nan=False),
    encoding="utf-8"
)

pd.DataFrame(results).to_csv(
    REPORT / "baseline_metrics.csv",
    index=False
)

print("\nALL BASELINE MODELS TRAINED")
print("BASELINE TRAINING PASSED")
