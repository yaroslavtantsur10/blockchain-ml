import hashlib
import json
import time
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import torch

from scipy.stats import spearmanr
from sklearn.metrics import (
    accuracy_score,
    balanced_accuracy_score,
    f1_score,
    average_precision_score,
    hamming_loss,
    mean_absolute_error,
    mean_squared_error
)
from torch.utils.data import DataLoader

from cnn import PhotoCNN
from cnn_dataset import PhotoDataset, TAGS

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data/processed"
MODELS = ROOT / "ml/models"
REPORT = ROOT / "reports/lr3/models"
OUT = ROOT / "reports/lr3/test"

OUT.mkdir(parents=True, exist_ok=True)

SEED = 42

device = torch.device(
    "cuda" if torch.cuda.is_available()
    else "cpu"
)

torch.manual_seed(SEED)
torch.backends.cudnn.benchmark = False
torch.backends.cudnn.deterministic = True

print("Device:", device, flush=True)

selection = json.loads(
    (REPORT / "selected_models.json")
    .read_text(encoding="utf-8-sig")
)

assert selection["selection_split"] == "validation"

for task in ["category", "tags", "quality"]:
    item = selection[task]
    path = ROOT / item["file"]

    actual = hashlib.sha256(
        path.read_bytes()
    ).hexdigest()

    assert actual == item["sha256"]

    print("HASH VERIFIED:", item["model"])

baseline_info = json.loads(
    (REPORT / "baseline_metrics.json")
    .read_text(encoding="utf-8-sig")
)

rf_info = json.loads(
    (REPORT / "rf_metrics.json")
    .read_text(encoding="utf-8-sig")
)

columns = baseline_info["feature_columns"]

assert len(columns) == 157
assert columns == rf_info["feature_columns"]
assert TAGS == baseline_info["tag_order"]
assert TAGS == rf_info["tag_order"]

features = pd.read_csv(DATA / "features.csv")
tags = pd.read_csv(DATA / "tags.csv")
quality = pd.read_csv(DATA / "quality_features.csv")

assert features["image_hash"].is_unique
assert tags["image_hash"].is_unique

for df in [features, quality]:

    groups = df.groupby("image_hash")["split"].nunique()

    assert groups.max() == 1

    assert np.isfinite(
        df[columns].to_numpy()
    ).all()

test = features[
    features["split"] == "test"
].copy()

test_tags = test.merge(
    tags[["image_hash", *TAGS]],
    on="image_hash",
    validate="one_to_one"
)

test_quality = quality[
    quality["split"] == "test"
].copy()

assert len(test) == 2997
assert len(test_tags) == 2997
assert len(test_quality) == 9600
assert test_quality["image_hash"].nunique() == 600

assert (
    test_quality.groupby("image_hash").size() == 16
).all()

print("TEST DATA VERIFIED")

validation = pd.concat([
    pd.read_csv(REPORT / "baseline_metrics.csv"),
    pd.read_csv(REPORT / "rf_metrics.csv"),
    pd.read_csv(REPORT / "cnn_metrics.csv"),
    pd.read_csv(REPORT / "rf_quality_tuning.csv")
], ignore_index=True)

validation = validation.drop_duplicates(
    subset="model", keep="first"
)

results = []


def metrics(task, y, pred, prob=None):

    if task == "category":
        return {
            "accuracy": float(
                accuracy_score(y, pred)
            ),
            "macro_f1": float(f1_score(
                y, pred,
                labels=list(range(6)),
                average="macro",
                zero_division=0
            )),
            "balanced_accuracy": float(
                balanced_accuracy_score(y, pred)
            )
        }

    if task == "tags":
        return {
            "micro_f1": float(f1_score(
                y, pred,
                average="micro",
                zero_division=0
            )),
            "macro_f1": float(f1_score(
                y, pred,
                average="macro",
                zero_division=0
            )),
            "mean_average_precision": float(
                average_precision_score(
                    y, prob, average="macro"
                )
            ),
            "hamming_loss": float(
                hamming_loss(y, pred)
            ),
            "exact_match_accuracy": float(
                accuracy_score(y, pred)
            )
        }

    return {
        "mae": float(
            mean_absolute_error(y, pred)
        ),
        "rmse": float(np.sqrt(
            mean_squared_error(y, pred)
        )),
        "spearman": float(
            spearmanr(y, pred).statistic
        )
    }


def save_result(name, task, records,
                y, pred, prob, seconds, path):

    assert len(records) == len(y) == len(pred)
    assert np.isfinite(pred).all()

    if prob is not None:
        assert np.isfinite(prob).all()
        assert ((prob >= 0) & (prob <= 1)).all()

    frame = pd.DataFrame({
        "image_hash": records["image_hash"].to_numpy()
    })

    if task == "category":

        frame["true_category"] = y
        frame["predicted_category"] = pred

        for i in range(6):
            frame[f"prob_{i}"] = prob[:, i]

    elif task == "tags":

        for i, tag in enumerate(TAGS):
            frame[f"{tag}_true"] = y[:, i]
            frame[f"{tag}_pred"] = pred[:, i]
            frame[f"{tag}_prob"] = prob[:, i]

    else:

        frame["distortion"] = (
            records["distortion"].to_numpy()
        )

        frame["severity"] = (
            records["severity"].to_numpy()
        )

        frame["quality_target"] = y
        frame["predicted_quality"] = pred

    frame.to_csv(
        OUT / f"{name}_predictions.csv",
        index=False
    )

    val = validation[
        validation["model"] == name
    ].iloc[0]

    info = {
        "model": name,
        "task": task,
        "selected": selection[task]["model"] == name,
        "evaluation_split": "test",
        "test_samples": len(y),
        "training_seconds":
            float(val["training_seconds"]),
        "prediction_seconds": seconds,
        "prediction_ms_per_image":
            seconds / len(y) * 1000,
        "model_size_bytes": path.stat().st_size,
        "sha256": hashlib.sha256(
            path.read_bytes()
        ).hexdigest(),
        **metrics(task, y, pred, prob)
    }

    if task == "tags":
        info["target_source"] = (
            "automatic_pseudo_labels"
        )

    if task == "quality":
        info["target_source"] = (
            "synthetic_relative_quality"
        )

    results.append(info)

    (OUT / f"{name}_metrics.json").write_text(
        json.dumps(info, indent=2, allow_nan=False),
        encoding="utf-8"
    )

    pd.DataFrame(results).to_csv(
        OUT / "test_metrics.csv",
        index=False
    )

    print(json.dumps(info, indent=2))
    print("TEST PASSED:", name, flush=True)


def evaluate_classical(name, task):

    path = MODELS / f"{name}.joblib"
    model = joblib.load(path)

    if task == "category":
        records = test
        y = records["category_id"].to_numpy()

    elif task == "tags":
        records = test_tags
        y = records[TAGS].to_numpy()

    else:
        records = test_quality
        y = records["quality_target"].to_numpy()

    X = records[columns]

    assert model.n_features_in_ == len(columns)

    if hasattr(model, "feature_names_in_"):
        assert list(model.feature_names_in_) == columns
    else:
        X = X.to_numpy()

    prob = None

    started = time.perf_counter()

    if task == "category":

        prob = np.asarray(model.predict_proba(X))

        assert list(model.classes_) == list(range(6))

        pred = prob.argmax(axis=1)

    elif task == "tags":

        raw = model.predict_proba(X)

        if isinstance(raw, list):

            probabilities = []

            for p, classes in zip(raw, model.classes_):

                classes = list(classes)

                if 1 in classes:
                    probabilities.append(
                        p[:, classes.index(1)]
                    )
                else:
                    probabilities.append(
                        np.zeros(len(X))
                    )

            prob = np.column_stack(probabilities)

        else:
            prob = np.asarray(raw)

        assert prob.shape == (len(X), len(TAGS))

        pred = np.asarray(model.predict(X)).astype(int)

    else:

        pred = np.clip(
            model.predict(X), 0, 100
        )

    seconds = time.perf_counter() - started

    save_result(
        name, task, records,
        y, pred, prob, seconds, path
    )


def synchronize():

    if device.type == "cuda":
        torch.cuda.synchronize()


def evaluate_cnn(task):

    name = f"cnn_{task}"
    path = MODELS / f"{name}.pt"

    checkpoint = torch.load(
        path,
        map_location=device,
        weights_only=True
    )

    assert checkpoint["task"] == task
    assert checkpoint["image_size"] == 128
    assert checkpoint["tag_order"] == TAGS

    model = PhotoCNN(
        checkpoint["outputs"]
    ).to(device)

    model.load_state_dict(
        checkpoint["state_dict"]
    )

    model.eval()

    dataset = PhotoDataset(task, "test")

    expected = 9600 if task == "quality" else 2997

    assert len(dataset) == expected

    loader = DataLoader(
        dataset,
        batch_size=32,
        shuffle=False,
        num_workers=0
    )

    targets = []
    probabilities = []
    seconds = 0.0

    with torch.inference_mode():

        for x, y in loader:

            x = x.to(device)

            synchronize()
            started = time.perf_counter()

            output = model(x)

            if task == "category":
                prob = output.softmax(dim=1)

            elif task == "tags":
                prob = output.sigmoid()

            else:
                prob = output.squeeze(1).sigmoid()

            synchronize()

            seconds += time.perf_counter() - started

            targets.append(y.numpy())
            probabilities.append(prob.cpu().numpy())

    y = np.concatenate(targets)
    prob = np.concatenate(probabilities)

    if task == "category":
        pred = prob.argmax(axis=1)

    elif task == "tags":
        pred = (prob >= 0.5).astype(int)

    else:
        y = y * 100
        pred = prob * 100
        prob = None

    records = pd.DataFrame(dataset.records)

    save_result(
        name, task, records,
        y, pred, prob, seconds, path
    )


for family in ["baseline", "rf"]:

    for task in ["category", "tags", "quality"]:

        name = f"{family}_{task}"

        print("\nEVALUATING:", name, flush=True)

        evaluate_classical(name, task)


for task in ["category", "tags", "quality"]:

    print("\nEVALUATING: cnn_" + task, flush=True)

    evaluate_cnn(task)


print("\nEVALUATING: selected RF Quality", flush=True)

evaluate_classical(
    "rf_quality_n150_d30", "quality"
)

assert len(results) == 10
assert sum(r["selected"] for r in results) == 3

summary = {
    "random_state": SEED,
    "evaluation_split": "test",
    "selection_split": "validation",
    "test_evaluated": True,
    "models_evaluated": len(results),
    "retraining_performed": False,
    "selected_model_hashes_verified": True,
    "models": results
}

(OUT / "test_metrics.json").write_text(
    json.dumps(summary, indent=2, allow_nan=False),
    encoding="utf-8"
)

print("\nALL 10 MODELS EVALUATED")
print("FINAL TEST EVALUATION PASSED")
