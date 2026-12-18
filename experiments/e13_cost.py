import csv
import json
from decimal import Decimal
from pathlib import Path

OUT = Path("reports/lr4/cost")

gas_rows = list(csv.DictReader(
    (OUT / "e13_e04_gas.csv").open(
        encoding="utf-8-sig", newline=""
    )
))

observations = json.loads(
    (OUT / "e13_gas_observations.json")
    .read_text(encoding="utf-8-sig")
)

base = json.loads(
    (OUT / "e13_base_fee_estimates.json")
    .read_text(encoding="utf-8-sig")
)

eth_prices = [
    Decimal(row["gasPriceWei"])
    for row in observations
    if row["network"] == "ethereum"
    and "gasPriceWei" in row
]

if len(gas_rows) != 5 or len(eth_prices) != 5:
    raise ValueError("Expected five gas measurements and prices")

if len(base["rows"]) != 30:
    raise ValueError("Expected 30 Base estimates")

wei_per_eth = Decimal(10) ** 18
scenarios_per_month = 1000 * 30

mean_gas = sum(
    Decimal(row["total_gas"]) for row in gas_rows
) / len(gas_rows)

eth_price = sum(eth_prices) / len(eth_prices)

eth_per_scenario = (
    mean_gas * eth_price / wei_per_eth
)

base_totals = {}

for row in base["rows"]:
    scenario = int(row["scenario"])
    base_totals.setdefault(scenario, Decimal(0))
    base_totals[scenario] += Decimal(row["totalEstimateWei"])

if len(base_totals) != 5:
    raise ValueError("Expected five Base scenarios")

base_per_scenario = (
    sum(base_totals.values())
    / len(base_totals)
    / wei_per_eth
)

report = {
    "scope": "Six E04 operations through purchase; excludes withdrawals and deployment",
    "scenarios_per_day": 1000,
    "days_per_month": 30,
    "scenarios_per_month": scenarios_per_month,
    "hardhat_mean_gas": str(mean_gas),
    "ethereum_mean_observed_gas_price_wei": str(eth_price),
    "ethereum_eth_per_scenario": str(eth_per_scenario),
    "ethereum_eth_per_month": str(
        eth_per_scenario * scenarios_per_month
    ),
    "base_eth_per_scenario_estimate": str(base_per_scenario),
    "base_eth_per_month_estimate": str(
        base_per_scenario * scenarios_per_month
    ),
    "base_snapshot_block": base["blockNumber"],
    "limitations": [
        "Gas measured on local Hardhat, not on Mainnet or Base",
        "Ethereum and Base fee observations were collected at different times",
        "Base L1 fee estimated from unsigned sample transactions",
        "Five short-term observations do not represent a monthly average",
        "No hosting, storage or oracle infrastructure costs included"
    ]
}

target = OUT / "e13_cost_summary.json"

target.write_text(
    json.dumps(report, indent=2),
    encoding="utf-8"
)

print(json.dumps(report, indent=2))
print("\nE13 ETH ESTIMATE SAVED")
