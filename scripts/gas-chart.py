from pathlib import Path
import pandas as pd
import matplotlib.pyplot as plt
import numpy as np

root = Path(__file__).resolve().parents[1]
folder = root / "reports" / "lr2" / "gas"

df = pd.read_csv(folder / "comparison.csv")

operations = [
    "submitDecision_1",
    "createListing_1",
    "mint_1",
    "buy",
    "cancelListing",
    "expireListing"
]

data = df.set_index("Operation").loc[operations]

labels = [
    "submitDecision",
    "createListing",
    "mint",
    "buy",
    "cancelListing",
    "expireListing"
]

x = np.arange(len(labels))
width = 0.36

fig, ax = plt.subplots(figsize=(12, 6))

before = ax.bar(
    x - width / 2,
    data["Before"],
    width,
    label="Before",
    color="#64748b"
)

after = ax.bar(
    x + width / 2,
    data["After"],
    width,
    label="After",
    color="#16a34a"
)

ax.bar_label(before, padding=3, fontsize=9)
ax.bar_label(after, padding=3, fontsize=9)

ax.set_ylabel("Gas used")
ax.set_title("PhotoChain: gas consumption before and after optimization")
ax.set_xticks(x, labels, rotation=20)
ax.set_ylim(0, data["Before"].max() * 1.18)
ax.legend()
ax.grid(axis="y", alpha=0.25)
ax.set_axisbelow(True)

fig.tight_layout()
fig.savefig(folder / "gas_comparison.png", dpi=300)
plt.close(fig)

print("Gas comparison chart saved")