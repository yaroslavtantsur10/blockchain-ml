import json
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
import seaborn as sns

from sklearn.metrics import (
    confusion_matrix,
    roc_curve,
    auc,
    precision_recall_curve,
    average_precision_score
)

ROOT = Path(__file__).resolve().parents[1]
TEST = ROOT / "reports/lr3/test"
MODELS = ROOT / "reports/lr3/models"
OUT = ROOT / "reports/lr3/figures"

OUT.mkdir(parents=True, exist_ok=True)

sns.set_theme(style="whitegrid")

plt.rcParams.update({
    "font.size": 11,
    "figure.figsize": (10, 6),
    "axes.titlesize": 14
})

CLASSES = [
    "Buildings", "Forest", "Glacier",
    "Mountain", "Sea", "Street"
]

TAGS = [
    "water", "vegetation", "snow_ice", "sky",
    "architecture", "road", "rocks", "urban"
]

saved = []


def save(name):
    plt.tight_layout()
    path = OUT / f"{name}.png"
    plt.savefig(path, dpi=180, bbox_inches="tight")
    plt.close("all")
    saved.append(path.name)
    print("SAVED:", path.name, flush=True)


metrics = pd.read_csv(TEST / "test_metrics.csv")
ci = pd.read_csv(TEST / "bootstrap_ci.csv")

assert len(metrics) == 10
assert len(ci) == 10

# 01-03. CNN learning curves

for number, task in enumerate(
    ["category", "tags", "quality"], start=1
):

    h = pd.read_csv(
        MODELS / f"cnn_{task}_history.csv"
    )

    metric = "mae" if task == "quality" else "macro_f1"

    info = json.loads(
        (MODELS / f"cnn_{task}_metrics.json")
        .read_text(encoding="utf-8-sig")
    )

    best = info["best_epoch"]

    fig, axes = plt.subplots(
        1, 2, figsize=(12, 5)
    )

    for split in ["train", "val"]:

        axes[0].plot(
            h["epoch"], h[f"{split}_loss"],
            marker="o", label=split
        )

        axes[1].plot(
            h["epoch"], h[f"{split}_{metric}"],
            marker="o", label=split
        )

    for ax in axes:
        ax.axvline(
            best, linestyle="--",
            color="gray", label="Best epoch"
        )
        ax.set_xlabel("Epoch")
        ax.legend()

    axes[0].set_title("Loss")
    axes[1].set_title(metric.upper())

    fig.suptitle(f"CNN learning curves: {task}")

    save(f"{number:02d}_learning_{task}")


# 04. Confusion matrix

cat = pd.read_csv(
    TEST / "cnn_category_predictions.csv"
)

cm = confusion_matrix(
    cat["true_category"],
    cat["predicted_category"],
    labels=range(6)
)

plt.figure(figsize=(9, 7))

sns.heatmap(
    cm, annot=True, fmt="d", cmap="Blues",
    xticklabels=CLASSES,
    yticklabels=CLASSES
)

plt.xlabel("Predicted category")
plt.ylabel("True category")
plt.title("CNN category confusion matrix")

save("04_confusion_matrix")


# 05. ROC curves

plt.figure()

for i, label in enumerate(CLASSES):

    y = (cat["true_category"] == i).astype(int)

    fpr, tpr, _ = roc_curve(
        y, cat[f"prob_{i}"]
    )

    plt.plot(
        fpr, tpr,
        label=f"{label}: AUC={auc(fpr, tpr):.3f}"
    )

plt.plot([0, 1], [0, 1], "--", color="gray")
plt.xlabel("False positive rate")
plt.ylabel("True positive rate")
plt.title("CNN category ROC curves")
plt.legend()

save("05_roc_category")


# 06. Precision-recall curves

tags = pd.read_csv(
    TEST / "cnn_tags_predictions.csv"
)

plt.figure()

for tag in TAGS:

    y = tags[f"{tag}_true"]
    prob = tags[f"{tag}_prob"]

    precision, recall, _ = precision_recall_curve(
        y, prob
    )

    ap = average_precision_score(y, prob)

    plt.plot(
        recall, precision,
        label=f"{tag}: AP={ap:.3f}"
    )

plt.xlabel("Recall")
plt.ylabel("Precision")
plt.title("CNN tags PR curves (pseudo-labels)")
plt.legend(fontsize=9)

save("06_pr_tags")


# 07. Feature importance

baseline = json.loads(
    (MODELS / "baseline_metrics.json")
    .read_text(encoding="utf-8-sig")
)

features = baseline["feature_columns"]

rf = joblib.load(
    ROOT / "ml/models/rf_quality_n150_d30.joblib"
)

assert len(features) == len(rf.feature_importances_)

importance = pd.Series(
    rf.feature_importances_,
    index=features
).nlargest(15).sort_values()

plt.figure(figsize=(10, 7))

importance.plot.barh()

plt.xlabel("Impurity-based importance")
plt.title("Random Forest quality: top 15 features")

save("07_feature_importance")


# 08. Model comparison with bootstrap CI

fig, axes = plt.subplots(
    1, 3, figsize=(16, 6)
)

for ax, task in zip(
    axes, ["category", "tags", "quality"]
):

    d = ci[ci["task"] == task].copy()

    point = d["point_estimate"].to_numpy()

    errors = np.vstack([
        point - d["ci95_low"].to_numpy(),
        d["ci95_high"].to_numpy() - point
    ])

    labels = d["model"].str.replace(
        f"_{task}", "", regex=False
    )

    ax.bar(
        labels, point,
        yerr=errors, capsize=5
    )

    ax.set_title(task.capitalize())
    ax.set_ylabel(
        "MAE" if task == "quality" else "Macro-F1"
    )

    ax.tick_params(axis="x", rotation=25)

    if task != "quality":
        ax.set_ylim(0, 1)

fig.suptitle("Test model comparison: 95% bootstrap CI")

save("08_model_comparison_ci")


# 09. Hyperparameter tuning

tuning = pd.read_csv(
    MODELS / "rf_quality_tuning.csv"
)

labels = [
    f"Trees={n}, depth={d}"
    for n, d in zip(
        tuning["n_estimators"],
        tuning["max_depth"]
    )
]

plt.figure(figsize=(10, 6))

plt.barh(labels, tuning["mae"])

plt.xlabel("Validation MAE (lower is better)")
plt.title("Random Forest hyperparameter tuning")

save("09_hyperparameter_tuning")


# 10. Category error analysis

errors = cat[
    cat["true_category"] != cat["predicted_category"]
].copy()

errors["pair"] = [
    f"{CLASSES[int(y)]} -> {CLASSES[int(p)]}"
    for y, p in zip(
        errors["true_category"],
        errors["predicted_category"]
    )
]

pairs = errors["pair"].value_counts().head(10)

plt.figure(figsize=(10, 6))

pairs.sort_values().plot.barh()

plt.xlabel("Number of incorrect predictions")
plt.title("Most frequent category classification errors")

save("10_category_errors")


# 11. Quality error analysis

quality = pd.read_csv(
    TEST / "rf_quality_n150_d30_predictions.csv"
)

quality["absolute_error"] = (
    quality["quality_target"]
    - quality["predicted_quality"]
).abs()

plt.figure(figsize=(11, 6))

sns.boxplot(
    data=quality,
    x="distortion",
    y="absolute_error",
    showfliers=False
)

plt.xlabel("Distortion type")
plt.ylabel("Absolute error")
plt.title("Quality errors by distortion type")
plt.xticks(rotation=20)

save("11_quality_errors")


# 12. Independent manual tag comparison

manual = pd.read_csv(
    TEST / "manual_cnn_tag_metrics.csv"
)

x = np.arange(len(manual))
width = 0.38

plt.figure(figsize=(11, 6))

plt.bar(
    x - width / 2,
    manual["manual_positives"],
    width, label="Manual labels"
)

plt.bar(
    x + width / 2,
    manual["predicted_positives"],
    width, label="CNN predictions"
)

plt.xticks(
    x, manual["tag"],
    rotation=25
)

plt.ylabel("Positive labels")
plt.title("Independent tag evaluation: 30 images")
plt.legend()

save("12_manual_tag_comparison")


assert len(saved) == 12

summary = {
    "figures": saved,
    "figure_count": len(saved),
    "retraining_performed": False,
    "bootstrap_repeats": 1000,
    "manual_tag_samples": 30
}

(OUT / "figures_summary.json").write_text(
    json.dumps(summary, indent=2),
    encoding="utf-8"
)

print("ALL 12 FIGURES GENERATED")
print("VISUALIZATION PASSED")
