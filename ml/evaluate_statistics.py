import json
from pathlib import Path

import numpy as np
import pandas as pd

from sklearn.metrics import (
    f1_score,
    precision_recall_fscore_support,
    hamming_loss,
    accuracy_score
)

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "reports/lr3/test"
DATA = ROOT / "reports/lr3/data"

SEED = 42
REPEATS = 1000

TAGS = [
    "water", "vegetation", "snow_ice", "sky",
    "architecture", "road", "rocks", "urban"
]

models = pd.read_csv(OUT / "test_metrics.csv")

assert len(models) == 10

results = []

for row in models.itertuples(index=False):

    name = row.model
    task = row.task

    print("BOOTSTRAP:", name, flush=True)

    df = pd.read_csv(
        OUT / f"{name}_predictions.csv"
    )

    rng = np.random.default_rng(SEED)

    scores = []

    if task == "category":

        assert df["image_hash"].is_unique

        df = df.sort_values("image_hash")

        y = df["true_category"].to_numpy()
        p = df["predicted_category"].to_numpy()

        metric = "macro_f1"

        for _ in range(REPEATS):

            idx = rng.integers(0, len(df), len(df))

            scores.append(f1_score(
                y[idx], p[idx],
                labels=list(range(6)),
                average="macro",
                zero_division=0
            ))

        unit = "image"

    elif task == "tags":

        assert df["image_hash"].is_unique

        df = df.sort_values("image_hash")

        y = df[
            [f"{tag}_true" for tag in TAGS]
        ].to_numpy()

        p = df[
            [f"{tag}_pred" for tag in TAGS]
        ].to_numpy()

        metric = "macro_f1"

        for _ in range(REPEATS):

            idx = rng.integers(0, len(df), len(df))

            scores.append(f1_score(
                y[idx], p[idx],
                average="macro",
                zero_division=0
            ))

        unit = "image"

    else:

        assert not df.duplicated([
            "image_hash", "distortion", "severity"
        ]).any()

        assert (
            df.groupby("image_hash").size() == 16
        ).all()

        df["absolute_error"] = np.abs(
            df["quality_target"]
            - df["predicted_quality"]
        )

        errors = df.groupby(
            "image_hash", sort=True
        )["absolute_error"].mean().to_numpy()

        assert len(errors) == 600

        metric = "mae"

        for _ in range(REPEATS):

            idx = rng.integers(
                0, len(errors), len(errors)
            )

            scores.append(errors[idx].mean())

        unit = "original_image_group"

    low, high = np.percentile(
        scores, [2.5, 97.5]
    )

    info = {
        "model": name,
        "task": task,
        "metric": metric,
        "point_estimate": float(
            getattr(row, metric)
        ),
        "bootstrap_mean": float(np.mean(scores)),
        "bootstrap_std": float(
            np.std(scores, ddof=1)
        ),
        "ci95_low": float(low),
        "ci95_high": float(high),
        "repeats": REPEATS,
        "random_state": SEED,
        "sampling_unit": unit
    }

    results.append(info)

    print(
        f"{name}: "
        f"{info['point_estimate']:.4f} "
        f"[{low:.4f}, {high:.4f}]",
        flush=True
    )

pd.DataFrame(results).to_csv(
    OUT / "bootstrap_ci.csv",
    index=False
)

(OUT / "bootstrap_ci.json").write_text(
    json.dumps(results, indent=2, allow_nan=False),
    encoding="utf-8"
)

print("BOOTSTRAP CONFIDENCE INTERVALS PASSED")

manual = pd.read_csv(DATA / "manual_tags.csv")

assert len(manual) == 30
assert manual["image_hash"].is_unique
assert manual[TAGS].isin([0, 1]).all().all()

predictions = pd.read_csv(
    OUT / "cnn_tags_predictions.csv"
)

assert predictions["image_hash"].is_unique

joined = manual.merge(
    predictions,
    on="image_hash",
    validate="one_to_one"
)

assert len(joined) == 30

y = joined[TAGS].to_numpy(dtype=int)

p = joined[
    [f"{tag}_pred" for tag in TAGS]
].to_numpy(dtype=int)

auto = joined[
    [f"{tag}_true" for tag in TAGS]
].to_numpy(dtype=int)

assert np.isin(p, [0, 1]).all()
assert np.isin(auto, [0, 1]).all()


def manual_metrics(target, predicted):

    return {
        "macro_f1": float(f1_score(
            target, predicted,
            average="macro",
            zero_division=0
        )),
        "micro_f1": float(f1_score(
            target, predicted,
            average="micro",
            zero_division=0
        )),
        "hamming_loss": float(
            hamming_loss(target, predicted)
        ),
        "exact_match_accuracy": float(
            accuracy_score(target, predicted)
        ),
        "label_agreement": float(
            np.mean(target == predicted)
        )
    }


summary = {
    "model": "cnn_tags",
    "samples": len(joined),
    "binary_decisions": int(y.size),
    "threshold": 0.5,
    "target_source": "manual_annotations",
    "threshold_tuned_on_manual_sample": False,
    "cnn_vs_manual": manual_metrics(y, p),
    "automatic_vs_manual": manual_metrics(y, auto),
    "unsupported_manual_tags": [
        tag for i, tag in enumerate(TAGS)
        if y[:, i].sum() == 0
    ],
    "limitations": [
        "Small sample of 30 test images",
        "Single human annotator",
        "Not a representative expert benchmark"
    ]
}

precision, recall, f1, support = (
    precision_recall_fscore_support(
        y, p,
        average=None,
        zero_division=0
    )
)

per_tag = pd.DataFrame({
    "tag": TAGS,
    "manual_positives": support,
    "predicted_positives": p.sum(axis=0),
    "precision": precision,
    "recall": recall,
    "f1": f1,
    "agreement": (y == p).mean(axis=0)
})

per_tag.to_csv(
    OUT / "manual_cnn_tag_metrics.csv",
    index=False
)

joined.to_csv(
    OUT / "manual_cnn_comparison.csv",
    index=False
)

(OUT / "manual_cnn_summary.json").write_text(
    json.dumps(summary, indent=2, allow_nan=False),
    encoding="utf-8"
)

print(json.dumps(summary, indent=2))
print(per_tag.to_string(index=False))

print("MANUAL CNN TAG EVALUATION PASSED")
print("ALL STATISTICAL CHECKS PASSED")
