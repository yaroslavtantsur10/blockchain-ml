import json
from pathlib import Path

import numpy as np
import pandas as pd
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "reports/lr4/gas"
FIG = ROOT / "reports/lr4/figures"

FIG.mkdir(parents=True, exist_ok=True)

df = pd.DataFrame(json.loads(
    (OUT / "e02_raw.json").read_text(
        encoding="utf-8-sig"
    )
))

assert len(df) == 50
assert df["transactionHash"].is_unique

df.to_csv(OUT / "e02_raw.csv", index=False)

records = df[df["experiment"] == "record_count"]
uri = df[df["experiment"] == "uri_length"]

def summarize(data, column):
    result = data.groupby(column).agg(
        repeats=("gasUsed", "size"),
        mean_gas=("gasUsed", "mean"),
        std_gas=("gasUsed", "std"),
        min_gas=("gasUsed", "min"),
        max_gas=("gasUsed", "max")
    )

    assert len(result) == 5
    assert result["repeats"].eq(5).all()

    return result

r = summarize(records, "records")
u = summarize(uri, "uriBytes")

r.to_csv(OUT / "e02_records_summary.csv")
u.to_csv(OUT / "e02_uri_summary.csv")

variation = float(
    (records["gasUsed"].max() -
     records["gasUsed"].min()) /
    records["gasUsed"].mean() * 100
)

ratio = float(
    u["mean_gas"].iloc[-1] /
    u["mean_gas"].iloc[0]
)

slope, intercept = np.polyfit(
    u.index.to_numpy(),
    u["mean_gas"].to_numpy(),
    1
)

summary = {
    "network": "hardhat",
    "measurements": len(df),
    "series": 5,
    "record_counts": [0, 10, 50, 100, 200],
    "uri_lengths": [32, 64, 128, 256, 512],
    "record_gas_variation_percent": variation,
    "uri_gas_ratio_512_to_32": ratio,
    "uri_gas_per_additional_byte": float(slope),
    "synthetic_decisions": True
}

(OUT / "e02_summary.json").write_text(
    json.dumps(summary, indent=2),
    encoding="utf-8"
)

plt.rcParams["font.family"] = "DejaVu Sans"

fig, ax = plt.subplots(figsize=(9, 5))

ax.errorbar(
    r.index,
    r["mean_gas"],
    yerr=r["std_gas"],
    marker="o",
    capsize=5,
    color="#24577a"
)

ax.set_xticks(r.index)
ax.set_ylim(0, 85000)
ax.set_xlabel(
    "\u041a\u0456\u043b\u044c\u043a\u0456\u0441\u0442\u044c \u043d\u0430\u044f\u0432\u043d\u0438\u0445 \u0437\u0430\u043f\u0438\u0441\u0456\u0432"
)
ax.set_ylabel("Gas used")
ax.set_title(
    "\u0412\u0438\u0442\u0440\u0430\u0442\u0438 \u0433\u0430\u0437\u0443: requestAnalysis"
)
ax.grid(alpha=0.25)

for x, y in zip(r.index, r["mean_gas"]):
    ax.annotate(
        f"{y:.1f}", (x, y),
        xytext=(0, -20 if x == 10 else 8),
        textcoords="offset points",
        ha="center"
    )

fig.tight_layout()
fig.savefig(
    FIG / "e02_gas_records.png",
    dpi=180,
    bbox_inches="tight"
)
plt.close(fig)

fig, ax = plt.subplots(figsize=(9, 5))

ax.errorbar(
    u.index,
    u["mean_gas"],
    yerr=u["std_gas"],
    marker="o",
    capsize=5,
    color="#24577a"
)

ax.set_xticks(u.index)
ax.set_ylim(0, 600000)
ax.set_xlabel(
    "\u0414\u043e\u0432\u0436\u0438\u043d\u0430 URI, \u0431\u0430\u0439\u0442\u0438"
)
ax.set_ylabel("Gas used")
ax.set_title(
    "\u0412\u0438\u0442\u0440\u0430\u0442\u0438 \u0433\u0430\u0437\u0443: mint"
)
ax.grid(alpha=0.25)

for x, y in zip(u.index, u["mean_gas"]):
    ax.annotate(
        f"{y:.0f}", (x, y),
        xytext=(0, 10),
        textcoords="offset points",
        ha="center"
    )

fig.tight_layout()
fig.savefig(
    FIG / "e02_gas_uri.png",
    dpi=180,
    bbox_inches="tight"
)
plt.close(fig)

print("RECORD COUNT:")
print(r.round(3).to_string())

print("\nURI LENGTH:")
print(u.round(3).to_string())

print(f"\nRecord gas variation: {variation:.5f}%")
print(f"URI gas increase: {ratio:.4f}x")
print(f"Additional gas per URI byte: {slope:.2f}")

print("E02 ANALYSIS COMPLETED")
