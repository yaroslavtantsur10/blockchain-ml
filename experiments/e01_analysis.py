import json
from pathlib import Path

import numpy as np
import pandas as pd
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "reports/lr4/blockchain"
FIG = ROOT / "reports/lr4/figures"

FIG.mkdir(parents=True, exist_ok=True)

rows = json.loads(
    (OUT / "e01_raw.json").read_text(
        encoding="utf-8-sig"
    )
)

df = pd.DataFrame(rows)

assert len(df) == 10
assert df["status"].eq("confirmed").all()
assert df["transactionHash"].is_unique
assert df.groupby("network").size().eq(5).all()

df.to_csv(
    OUT / "e01_raw.csv",
    index=False
)

summary = df.groupby("network").agg(
    transactions=("seconds", "size"),
    mean_seconds=("seconds", "mean"),
    median_seconds=("seconds", "median"),
    std_seconds=("seconds", "std"),
    min_seconds=("seconds", "min"),
    max_seconds=("seconds", "max"),
    p95_seconds=("seconds", lambda x: np.percentile(x, 95)),
    mean_gas=("gasUsed", "mean")
)

summary.to_csv(
    OUT / "e01_summary.csv"
)

local = df.loc[
    df["network"] == "hardhat", "seconds"
].to_numpy()

sepolia = df.loc[
    df["network"] == "sepolia", "seconds"
].to_numpy()

ratio = sepolia.mean() / local.mean()
p95 = float(np.percentile(sepolia, 95))

result = {
    "operation": "requestAnalysis",
    "repeats_per_network": 5,
    "confirmed_transactions": len(df),
    "success_rate": 1.0,
    "sepolia_to_local_mean_ratio": float(ratio),
    "sepolia_p95_seconds": p95,
    "nfr05_limit_seconds": 60,
    "nfr05_passed": bool(p95 <= 60),
    "confirmations": 1
}

(OUT / "e01_summary.json").write_text(
    json.dumps(result, indent=2),
    encoding="utf-8"
)

plt.rcParams["font.family"] = "DejaVu Sans"

fig, ax = plt.subplots(figsize=(9, 6))

ax.boxplot(
    [local, sepolia],
    tick_labels=["Hardhat", "Sepolia"],
    patch_artist=True,
    boxprops={"facecolor": "#dceaf5"},
    medianprops={"color": "#b45309", "linewidth": 2}
)

for i, values in enumerate([local, sepolia], 1):
    ax.scatter(
        np.full(len(values), i),
        values,
        color="#24577a",
        alpha=0.8,
        zorder=3
    )

ax.set_yscale("log")
ax.set_ylabel(
    "\u0427\u0430\u0441, \u0441 (\u043b\u043e\u0433. \u0448\u043a\u0430\u043b\u0430)"
)

ax.set_title(
    "\u0417\u0430\u0442\u0440\u0438\u043c\u043a\u0430 \u043f\u0456\u0434\u0442\u0432\u0435\u0440\u0434\u0436\u0435\u043d\u043d\u044f \u0442\u0440\u0430\u043d\u0437\u0430\u043a\u0446\u0456\u0439 requestAnalysis"
)

ax.grid(axis="y", alpha=0.25)

ax.axhline(
    60,
    color="#777777",
    linestyle="--",
    label="NFR-05: 60 s"
)

ax.legend()

fig.tight_layout()

fig.savefig(
    FIG / "e01_confirmation_latency.png",
    dpi=180,
    bbox_inches="tight"
)

plt.close(fig)

print(summary.round(5).to_string())
print(f"\nSepolia / Hardhat: {ratio:.2f}x")
print(f"Sepolia p95: {p95:.3f} s")
print("NFR-05:", "PASSED" if p95 <= 60 else "FAILED")
print("E01 ANALYSIS COMPLETED")
