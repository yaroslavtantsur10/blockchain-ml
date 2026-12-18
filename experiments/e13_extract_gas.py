import csv
import json
from pathlib import Path

source = Path("reports/lr4/scenario/e04_raw.json")
out = Path("reports/lr4/cost")
out.mkdir(parents=True, exist_ok=True)

runs = json.loads(
    source.read_text(encoding="utf-8-sig")
)

operations = [
    "request",
    "decision",
    "mint",
    "approve",
    "listing",
    "buy"
]

rows = []

for run in runs:
    row = {"scenario": run["scenario"]}

    for operation in operations:
        row[operation] = int(
            run["transactions"][operation]["gas"]
        )

    row["total_gas"] = sum(
        row[operation] for operation in operations
    )

    rows.append(row)

target = out / "e13_e04_gas.csv"

with target.open(
    "w", newline="", encoding="utf-8"
) as file:
    writer = csv.DictWriter(
        file, fieldnames=rows[0].keys()
    )
    writer.writeheader()
    writer.writerows(rows)

for row in rows:
    print(
        f"Scenario {row['scenario']}:",
        f"{row['total_gas']} gas"
    )

average = sum(row["total_gas"] for row in rows) / len(rows)

print(f"Mean: {average:.2f} gas")
print("Saved:", target)
