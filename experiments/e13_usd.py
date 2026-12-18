import json
from decimal import Decimal
from pathlib import Path

import matplotlib.pyplot as plt

OUT = Path("reports/lr4/cost")
FIG = Path("reports/lr4/figures")

cost = json.loads(
    (OUT / "e13_cost_summary.json")
    .read_text(encoding="utf-8-sig")
)

price = json.loads(
    (OUT / "e13_eth_price.json")
    .read_text(encoding="utf-8-sig")
)

eth_usd = Decimal(str(price["price_usd"]))

ethereum_scenario = Decimal(
    cost["ethereum_eth_per_scenario"]
) * eth_usd

base_scenario = Decimal(
    cost["base_eth_per_scenario_estimate"]
) * eth_usd

ethereum_month = Decimal(
    cost["ethereum_eth_per_month"]
) * eth_usd

base_month = Decimal(
    cost["base_eth_per_month_estimate"]
) * eth_usd

report = {
    "eth_usd": str(eth_usd),
    "price_source": price["source"],
    "price_updated_utc": price["source_updated_utc"],
    "scenarios_per_month": cost["scenarios_per_month"],
    "ethereum_usd_per_scenario": str(ethereum_scenario),
    "ethereum_usd_per_month": str(ethereum_month),
    "base_usd_per_scenario_estimate": str(base_scenario),
    "base_usd_per_month_estimate": str(base_month),
    "limitations": cost["limitations"]
}

(OUT / "e13_usd_summary.json").write_text(
    json.dumps(report, indent=2),
    encoding="utf-8"
)

FIG.mkdir(parents=True, exist_ok=True)

fig, ax = plt.subplots(figsize=(8, 5))

values = [float(ethereum_month), float(base_month)]

bars = ax.bar(
    ["Ethereum Mainnet", "Base"],
    values,
    color=["#477da8", "#e58b34"]
)

for bar, value in zip(bars, values):
    ax.annotate(
        f"{value:,.2f} USD",
        (bar.get_x() + bar.get_width() / 2, bar.get_height()),
        xytext=(0, 7),
        textcoords="offset points",
        ha="center"
    )

ax.set_ylabel("Оцінка комісій за місяць, USD")
ax.set_title("30 000 сценаріїв E04 за місяць")
ax.set_ylim(0, max(values) * 1.18)
ax.grid(axis="y", alpha=0.25)

fig.tight_layout()
fig.savefig(FIG / "e13_monthly_cost.png", dpi=180)
plt.close(fig)

print(json.dumps(report, indent=2))
print("\nE13 USD ESTIMATE SAVED")
