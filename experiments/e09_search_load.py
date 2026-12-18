import asyncio
import csv
import time
from pathlib import Path

import httpx
import numpy as np

OUT = Path("reports/lr4/centralized")
RAW = OUT / "e09_search_raw.csv"
RUNS = OUT / "e09_search_runs.csv"

URL = "http://127.0.0.1:8006/api/listings"
PARAMS = {
    "tag": "sky",
    "min_quality": 85,
    "limit": 20
}

USERS = 10
SERIES = 5
REQUESTS_PER_USER = 10

if RAW.exists() or RUNS.exists():
    raise RuntimeError(
        "Search results already exist; do not overwrite"
    )

OUT.mkdir(parents=True, exist_ok=True)

rows = []
summaries = []


def save():
    for path, data in [(RAW, rows), (RUNS, summaries)]:
        if not data:
            continue

        with path.open(
            "w", newline="", encoding="utf-8"
        ) as file:
            writer = csv.DictWriter(
                file, fieldnames=data[0].keys()
            )
            writer.writeheader()
            writer.writerows(data)


async def measure(client, series, user, request):
    started = time.perf_counter()
    status = 0
    error = ""

    try:
        response = await client.get(URL, params=PARAMS)
        status = response.status_code

        if status != 200:
            error = f"HTTP {status}"
        else:
            data = response.json()

            ids = [
                item["listingId"]
                for item in data["items"]
            ]

            if data["total"] != 6 or ids != list(range(5, 11)):
                error = "Unexpected search result"

    except Exception as exc:
        error = type(exc).__name__

    return {
        "users": USERS,
        "series": series,
        "user": user,
        "request": request,
        "seconds": time.perf_counter() - started,
        "status": status,
        "success": status == 200 and not error,
        "error": error
    }


async def virtual_user(client, series, user, gate):
    await gate.wait()
    result = []

    for request in range(1, REQUESTS_PER_USER + 1):
        result.append(
            await measure(client, series, user, request)
        )

    return result


async def main():
    async with httpx.AsyncClient(
        timeout=60.0,
        limits=httpx.Limits(
            max_connections=200,
            max_keepalive_connections=200
        ),
        trust_env=False
    ) as client:

        warmup = await asyncio.gather(*[
            measure(client, 0, user, 0)
            for user in range(1, USERS + 1)
        ])

        if not all(row["success"] for row in warmup):
            raise RuntimeError("Warmup failed")

        for series in range(1, SERIES + 1):
            gate = asyncio.Event()

            tasks = [
                asyncio.create_task(
                    virtual_user(client, series, user, gate)
                )
                for user in range(1, USERS + 1)
            ]

            started = time.perf_counter()
            gate.set()

            batches = await asyncio.gather(*tasks)
            elapsed = time.perf_counter() - started

            batch = [
                row for group in batches for row in group
            ]

            rows.extend(batch)

            good = [
                row["seconds"]
                for row in batch
                if row["success"]
            ]

            summaries.append({
                "series": series,
                "requests": len(batch),
                "successful": len(good),
                "errors": len(batch) - len(good),
                "elapsed_seconds": elapsed,
                "p95_seconds": (
                    float(np.percentile(good, 95))
                    if good else None
                ),
                "successful_rps": len(good) / elapsed
            })

            save()

            print(
                f"Series {series}/5:",
                f"success={len(good)}/{len(batch)}",
                f"p95={summaries[-1]['p95_seconds']}",
                f"successful_RPS={summaries[-1]['successful_rps']:.2f}",
                flush=True
            )

            await asyncio.sleep(2)

    print("\nE09 SEARCH MEASUREMENTS COMPLETED")
    print("Raw:", RAW)
    print("Series:", RUNS)


if __name__ == "__main__":
    asyncio.run(main())
