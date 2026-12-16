import json
import csv
from pathlib import Path

root = Path(__file__).resolve().parents[1]
folder = root / "reports" / "lr2" / "gas"

eth_usd = 3000
gas_prices = [10, 50]

rows = []

for phase in ["before", "after"]:
    report = json.loads(
        (folder / f"{phase}.json").read_text(
            encoding="utf-8"
        )
    )

    scenarios = {
        "deployment": report["summary"]["deploymentGas"],
        "model_registration": report["summary"]["modelRegistrationGas"],
        "sale": report["summary"]["saleGas"],
        "initial_sale": report["summary"]["initialSaleGas"]
    }

    for scenario, gas in scenarios.items():
        for gwei in gas_prices:
            cost_eth = gas * gwei / 10**9
            cost_usd = cost_eth * eth_usd

            rows.append({
                "phase": phase,
                "scenario": scenario,
                "gas_used": gas,
                "gas_price_gwei": gwei,
                "eth_usd_assumed": eth_usd,
                "cost_eth": f"{cost_eth:.9f}",
                "cost_usd": f"{cost_usd:.4f}"
            })

with (folder / "cost_scenarios.csv").open(
    "w", newline="", encoding="utf-8"
) as file:
    writer = csv.DictWriter(
        file, fieldnames=list(rows[0])
    )
    writer.writeheader()
    writer.writerows(rows)

for row in rows:
    print(
        row["phase"],
        row["scenario"],
        row["gas_price_gwei"],
        "Gwei:",
        row["cost_eth"],
        "ETH /",
        row["cost_usd"],
        "USD"
    )

print("COST CALCULATION COMPLETED")