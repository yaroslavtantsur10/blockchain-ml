from pathlib import Path

import pandas as pd
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "reports/lr4/load"
FIG = ROOT / "reports/lr4/figures"

df = pd.read_csv(OUT / "e03_summary.csv")

x = df["users"]

fig, ax = plt.subplots(figsize=(8, 5))

ax.plot(
    x, df["p50_seconds"],
    marker="o", label="p50"
)

ax.plot(
    x, df["p95_seconds"],
    marker="s", label="p95"
)

ax.axhline(
    1, color="red", linestyle="--",
    label="NFR-08: 1 с"
)

ax.set_xticks(x)
ax.set_ylim(0, 68)
ax.set_xlabel("Кількість одночасних користувачів")
ax.set_ylabel("Час відповіді, с")
ax.set_title("Затримка пошуку через API")
ax.grid(alpha=0.25)
ax.legend()

ax.annotate(
    "98,41% помилок",
    xy=(200, df.iloc[-1]["p95_seconds"]),
    xytext=(-12, 12),
    textcoords="offset points",
    ha="right",
    fontsize=9
)

fig.tight_layout()

fig.savefig(
    FIG / "e03_latency.png",
    dpi=180,
    bbox_inches="tight"
)

plt.close(fig)

fig, ax = plt.subplots(figsize=(8, 5))

ax.plot(
    x, df["successful_rps"],
    marker="o", color="#24577a"
)

ax.set_xticks(x)
ax.set_ylim(0, 4.8)
ax.set_xlabel("Кількість одночасних користувачів")
ax.set_ylabel("Успішних запитів/с")
ax.set_title("Пропускна здатність API")
ax.grid(alpha=0.25)

for users, rps in zip(x, df["successful_rps"]):

    ax.annotate(
        f"{rps:.2f}",
        (users, rps),
        xytext=(0, 10),
        textcoords="offset points",
        ha="center"
    )

fig.tight_layout()

fig.savefig(
    FIG / "e03_throughput.png",
    dpi=180,
    bbox_inches="tight"
)

plt.close(fig)

print("E03 FIGURES UPDATED")
