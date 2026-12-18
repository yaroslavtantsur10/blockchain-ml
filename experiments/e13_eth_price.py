import json
from datetime import datetime, timezone
from pathlib import Path

import httpx

url = (
    "https://api.coingecko.com/api/v3/simple/price"
    "?ids=ethereum&vs_currencies=usd"
    "&include_last_updated_at=true"
)

target = Path("reports/lr4/cost/e13_eth_price.json")

if target.exists():
    raise RuntimeError(
        "Price observation already exists; do not overwrite"
    )

with httpx.Client(timeout=20, trust_env=False) as client:
    response = client.get(url)
    response.raise_for_status()
    data = response.json()["ethereum"]

price = data["usd"]
updated = data["last_updated_at"]

if price <= 0:
    raise ValueError("Invalid ETH price")

report = {
    "asset": "ETH",
    "currency": "USD",
    "price_usd": price,
    "source": url,
    "source_updated_unix": updated,
    "source_updated_utc": datetime.fromtimestamp(
        updated, timezone.utc
    ).isoformat(),
    "retrieved_utc": datetime.now(
        timezone.utc
    ).isoformat()
}

target.parent.mkdir(parents=True, exist_ok=True)
target.write_text(
    json.dumps(report, indent=2),
    encoding="utf-8"
)

print(json.dumps(report, indent=2))
print("ETH PRICE SAVED")
