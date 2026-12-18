import csv
import json
from pathlib import Path

import matplotlib.pyplot as plt

ROOT = Path.cwd()
OUT = ROOT / "reports/lr4/e12_results"
FIG = ROOT / "reports/lr4/figures"

rows = []

for run in range(1, 6):
    path = OUT / f"coverage_run_{run}.json"

    data = json.loads(
        path.read_text(encoding="utf-8-sig")
    )

    line_values = []
    branch_values = []

    for contract in data.values():
        line_values.extend(contract["l"].values())

        for hits in contract["b"].values():
            branch_values.extend(hits)

    if not line_values or not branch_values:
        raise ValueError(f"No coverage data in run {run}")

    rows.append({
        "run": run,
        "lines_percent": 100 * sum(x > 0 for x in line_values) / len(line_values),
        "branches_percent": 100 * sum(x > 0 for x in branch_values) / len(branch_values),
        "lines_total": len(line_values),
        "branches_total": len(branch_values)
    })

summary = OUT / "e12_summary.csv"

with summary.open("w", newline="", encoding="utf-8") as file:
    writer = csv.DictWriter(file, fieldnames=rows[0].keys())
    writer.writeheader()
    writer.writerows(rows)

for row in rows:
    print(
        f"Run {row['run']}:",
        f"lines={row['lines_percent']:.2f}%",
        f"branches={row['branches_percent']:.2f}%"
    )

FIG.mkdir(parents=True, exist_ok=True)

fig, ax = plt.subplots(figsize=(8, 5))

x = [row["run"] for row in rows]

ax.plot(
    x, [row["lines_percent"] for row in rows],
    marker="o", label="Рядки"
)

ax.plot(
    x, [row["branches_percent"] for row in rows],
    marker="s", label="Гілки"
)

ax.axhline(
    85, color="red", linestyle="--",
    label="NFR-06: 85%"
)

ax.set_xticks(x)
ax.set_ylim(80, 102)
ax.set_xlabel("Номер запуску")
ax.set_ylabel("Покриття, %")
ax.set_title("Покриття смартконтрактів тестами")
ax.grid(alpha=0.25)
ax.legend()

fig.tight_layout()
fig.savefig(FIG / "e12_coverage.png", dpi=180)
plt.close(fig)

print("E12 SUMMARY AND FIGURE CREATED")
