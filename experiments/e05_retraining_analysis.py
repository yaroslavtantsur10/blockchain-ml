import json
from pathlib import Path

import pandas as pd
import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parents[1]
REPORT = ROOT / "reports/lr4/ml"
SOURCE = REPORT / "retraining"
FIGURES = ROOT / "reports/lr4/figures"

FIGURES.mkdir(parents=True, exist_ok=True)

rows = []

for task in ("category", "tags"):
    for seed in range(42, 47):
        path = (
            SOURCE
            / f"seed_{seed}"
            / f"cnn_{task}_metrics.json"
        )

        data = json.loads(
            path.read_text(encoding="utf-8-sig")
        )

        assert data["random_state"] == seed
        assert data["model"] == f"cnn_{task}"
        assert data["evaluation_split"] == "validation"
        assert data["test_evaluated"] is False
        assert data["serialization_check_passed"]
        assert data["training_samples"] == 11204
        assert data["validation_samples"] == 2802

        rows.append({
            "task": task,
            "seed": seed,
            "macro_f1": data["macro_f1"],
            "micro_f1": data.get("micro_f1"),
            "accuracy": data.get("accuracy"),
            "mean_average_precision": data.get(
                "mean_average_precision"
            ),
            "best_epoch": data["best_epoch"],
            "training_seconds": data["training_seconds"]
        })

runs = pd.DataFrame(rows)

assert len(runs) == 10

runs.to_csv(
    REPORT / "e05_retraining_runs.csv",
    index=False
)

summary = []

for task, group in runs.groupby("task"):
    metrics = ["macro_f1", "training_seconds"]

    if task == "category":
        metrics.append("accuracy")
    else:
        metrics.extend([
            "micro_f1",
            "mean_average_precision"
        ])

    for metric in metrics:
        values = group[metric]

        summary.append({
            "task": task,
            "metric": metric,
            "runs": len(values),
            "mean": values.mean(),
            "std": values.std(ddof=1),
            "median": values.median(),
            "min": values.min(),
            "max": values.max()
        })

result = pd.DataFrame(summary)

result.to_csv(
    REPORT / "e05_retraining_summary.csv",
    index=False
)

fig, ax = plt.subplots(figsize=(9, 5))

labels = {
    "category": "\u041a\u0430\u0442\u0435\u0433\u043e\u0440\u0456\u0457",
    "tags": "\u0422\u0435\u0433\u0438"
}

for task, group in runs.groupby("task"):
    ax.plot(
        group["seed"],
        group["macro_f1"],
        marker="o",
        linewidth=2,
        label=labels[task]
    )

ax.set_xlabel("Seed")
ax.set_ylabel("Macro-F1 (validation)")
ax.set_title(
    "\u0421\u0442\u0430\u0431\u0456\u043b\u044c\u043d\u0456\u0441\u0442\u044c "
    "\u043d\u0430\u0432\u0447\u0430\u043d\u043d\u044f CNN"
)

ax.set_xticks(range(42, 47))
ax.set_ylim(0.70, 0.86)
ax.grid(alpha=0.25)
ax.legend()

fig.tight_layout()

fig.savefig(
    FIGURES / "e05_retraining.png",
    dpi=200
)

plt.close(fig)

print(result.to_string(index=False))
print("\nRETRAINING RUNS:", len(runs))
print("E05 RETRAINING ANALYSIS PASSED")
