import json
from pathlib import Path

import httpx

image_hash = (
    "0xa4dbd8a5a02d063f0b8a3107cac57aec"
    "362163e437a3a9c17e3cfea52bc1e8fb"
)

path = f"/api/images/{image_hash}/integrity"

out = Path("reports/lr4/reliability")
out.mkdir(parents=True, exist_ok=True)

with httpx.Client(timeout=10, trust_env=False) as client:
    before = client.get("http://127.0.0.1:8002" + path)

    results = []

    for run in range(1, 6):
        try:
            response = client.get(
                "http://127.0.0.1:8005" + path
            )

            results.append({
                "run": run,
                "status": response.status_code,
                "body": response.text[:150]
            })

            print(
                f"Run {run}/5:",
                f"HTTP {response.status_code}"
            )

        except httpx.RequestError as error:
            results.append({
                "run": run,
                "status": None,
                "error": type(error).__name__
            })

            print(f"Run {run}/5:", type(error).__name__)

    after = client.get("http://127.0.0.1:8002" + path)

def healthy(response):
    return (
        response.status_code == 200
        and response.json().get("valid") is True
    )

report = {
    "scenario": "database path is a directory",
    "note": "Tests failure to open SQLite, not a disk failure during a write",
    "baseline_before_valid": healthy(before),
    "failure_responses": results,
    "baseline_after_valid": healthy(after),
    "faulty_api_returned_http_500": all(
        item.get("status") == 500
        for item in results
    )
}

target = out / "e11_storage_failure.json"
target.write_text(
    json.dumps(report, indent=2),
    encoding="utf-8"
)

print("Baseline before:", report["baseline_before_valid"])
print("Baseline after:", report["baseline_after_valid"])
print("Saved:", target)
