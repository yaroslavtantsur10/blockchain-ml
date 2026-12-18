from pathlib import Path

import pandas as pd
import matplotlib.pyplot as plt

root = Path.cwd()
central = pd.read_csv(
    root / "reports/lr4/centralized/e09_search_runs.csv"
)

photo = pd.read_csv(
    root / "reports/lr4/load/e03_runs.csv"
)

photo = photo[photo["users"] == 10].sort_values("series")
central = central.sort_values("series")

if len(photo) != 5 or len(central) != 5:
    raise ValueError("Expected five series for each system")

if not photo["series"].tolist() == central["series"].tolist():
    raise ValueError("Series numbers do not match")

summary = pd.DataFrame([
    {
        "system": "centralized",
        "series": len(central),
        "requests": int(central["requests"].sum()),
        "errors": int(central["errors"].sum()),
        "mean_successful_rps": central["successful_rps"].mean(),
        "min_successful_rps": central["successful_rps"].min(),
        "max_successful_rps": central["successful_rps"].max()
    },
    {
        "system": "photochain_hardhat",
        "series": len(photo),
        "requests": int(photo["requests"].sum()),
        "errors": int(photo["errors"].sum()),
        "mean_successful_rps": photo["successful_rps"].mean(),
        "min_successful_rps": photo["successful_rps"].min(),
        "max_successful_rps": photo["successful_rps"].max()
    }
])

out = root / "reports/lr4/centralized"
summary.to_csv(
    out / "e09_search_summary.csv",
    index=False
)

fig, ax = plt.subplots(figsize=(9, 5))

ax.plot(
    central["series"],
    central["successful_rps"],
    marker="o",
    label="Централізований пошук"
)

ax.plot(
    photo["series"],
    photo["successful_rps"],
    marker="s",
    label="PhotoChain / Hardhat"
)

ax.set_xticks(range(1, 6))
ax.set_xlabel("Номер серії")
ax.set_ylabel("Успішних запитів/с")
ax.set_title("Пошук за навантаження 10 користувачів")
ax.grid(alpha=0.25)
ax.legend()

fig.tight_layout()

target = root / "reports/lr4/figures/e09_search_rps.png"
target.parent.mkdir(parents=True, exist_ok=True)
fig.savefig(target, dpi=180)
plt.close(fig)

print(summary.round(4).to_string(index=False))
print("\nSEARCH COMPARISON CREATED")
