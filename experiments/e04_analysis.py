from pathlib import Path
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt

root = Path(__file__).resolve().parents[1]
src = root / "reports/lr4/scenario/e04_raw.csv"
out = root / "reports/lr4/figures/e04_scenario_time.png"

df = pd.read_csv(src)

assert len(df) == 5
assert df["success"].astype(str).str.lower().eq("true").all()

stages = {
    "Завантаження": ["upload_seconds"],
    "Запит у блокчейн": ["request_seconds"],
    "Пошук події": ["event_scan_seconds"],
    "ML-аналіз": ["ml_seconds"],
    "Запис рішення": ["decision_seconds"],
    "Інші дії оракула": ["oracle_overhead_seconds"],
    "Випуск NFT": ["mint_seconds"],
    "Дозвіл і оголошення": ["approve_seconds", "listing_seconds"],
    "Пошук через API": ["search_seconds"],
    "Купівля": ["buy_seconds"]
}

values = {
    name: df[columns].sum(axis=1).to_numpy()
    for name, columns in stages.items()
}

measured = np.sum(list(values.values()), axis=0)
other = df["total_seconds"].to_numpy() - measured

if (other < -0.01).any():
    raise ValueError("Перевірте перекриття вимірювань часу")

values["Перевірки та інші дії"] = np.maximum(other, 0)

fig, ax = plt.subplots(figsize=(11, 6))

bottom = np.zeros(len(df))

for name, data in values.items():
    ax.bar(
        df["scenario"].astype(str),
        data,
        bottom=bottom,
        label=name
    )
    bottom += data

ax.set_xlabel("Номер сценарію")
ax.set_ylabel("Час, с")
ax.set_title("Тривалість етапів повного сценарію PhotoChain")
ax.legend(loc="upper right", fontsize=8)
ax.grid(axis="y", alpha=0.25)

fig.tight_layout()
out.parent.mkdir(parents=True, exist_ok=True)
fig.savefig(out, dpi=180, bbox_inches="tight")
plt.close(fig)

print("E04 FIGURE CREATED:", out)
