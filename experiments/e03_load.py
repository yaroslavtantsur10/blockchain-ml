import json
import time
import asyncio
from pathlib import Path

import httpx
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "reports/lr4/load"
FIG = ROOT / "reports/lr4/figures"

URL = "http://127.0.0.1:8002/api/listings"

LEVELS = [10, 50, 100, 200]
SERIES = 5
REQUESTS_PER_USER = 10

PARAMS = {
    "tag": "sky",
    "min_quality": 85,
    "limit": 20
}

rows = []
runs = []


async def measure(client, users, series, user, request):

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
        "users": users,
        "series": series,
        "user": user,
        "request": request,
        "seconds": time.perf_counter() - started,
        "status": status,
        "success": status == 200 and not error,
        "error": error
    }


async def virtual_user(client, users, series, user, gate):

    await gate.wait()

    results = []

    for request in range(1, REQUESTS_PER_USER + 1):
        results.append(
            await measure(
                client, users, series, user, request
            )
        )

    return results


def save_progress():

    pd.DataFrame(rows).to_csv(
        OUT / "e03_raw.csv", index=False
    )

    pd.DataFrame(runs).to_csv(
        OUT / "e03_runs.csv", index=False
    )


async def main():

    async with httpx.AsyncClient(
        timeout=60.0,
        limits=httpx.Limits(
            max_connections=200,
            max_keepalive_connections=200
        ),
        trust_env=False
    ) as client:

        print("Checking fixed catalog...", flush=True)

        response = await client.get(
            URL, params={"limit": 20}
        )

        response.raise_for_status()
        assert response.json()["total"] == 10

        print("Catalog verified: 10 active listings")

        for users in LEVELS:

            print(f"\nUSERS: {users}", flush=True)

            warmup = await asyncio.gather(*[
                measure(client, users, 0, i, 0)
                for i in range(1, users + 1)
            ])

            print(
                "Warmup successful:",
                sum(r["success"] for r in warmup),
                "/", users,
                flush=True
            )

            for series in range(1, SERIES + 1):

                gate = asyncio.Event()

                tasks = [
                    asyncio.create_task(
                        virtual_user(
                            client, users, series, user, gate
                        )
                    )
                    for user in range(1, users + 1)
                ]

                started = time.perf_counter()
                gate.set()

                batches = await asyncio.gather(*tasks)

                elapsed = time.perf_counter() - started

                batch = [
                    row
                    for group in batches
                    for row in group
                ]

                rows.extend(batch)

                good = [
                    r["seconds"]
                    for r in batch
                    if r["success"]
                ]

                errors = len(batch) - len(good)

                result = {
                    "users": users,
                    "series": series,
                    "requests": len(batch),
                    "successful": len(good),
                    "errors": errors,
                    "error_percent": errors / len(batch) * 100,
                    "mean_seconds": float(np.mean(good)) if good else None,
                    "p50_seconds": float(np.median(good)) if good else None,
                    "p95_seconds": float(np.percentile(good, 95)) if good else None,
                    "elapsed_seconds": elapsed,
                    "rps": len(batch) / elapsed,
                    "successful_rps": len(good) / elapsed
                }

                runs.append(result)
                save_progress()

                print(
                    f"Series {series}/{SERIES}",
                    f"| p95={result['p95_seconds']}",
                    f"| RPS={result['successful_rps']:.2f}",
                    f"| errors={errors}",
                    flush=True
                )

                await asyncio.sleep(2)

    df = pd.DataFrame(rows)
    series_df = pd.DataFrame(runs)

    summary = []

    for users in LEVELS:

        group = df[df["users"] == users]
        good = group[group["success"]]["seconds"]
        series = series_df[series_df["users"] == users]

        summary.append({
            "users": users,
            "series": len(series),
            "requests": len(group),
            "successful": len(good),
            "errors": len(group) - len(good),
            "error_percent": (1 - len(good) / len(group)) * 100,
            "mean_seconds": good.mean(),
            "p50_seconds": good.median(),
            "p95_seconds": good.quantile(0.95),
            "p95_series_std": series["p95_seconds"].std(),
            "mean_rps": series["rps"].mean(),
            "successful_rps": series["successful_rps"].mean()
        })

    result = pd.DataFrame(summary)

    result.to_csv(
        OUT / "e03_summary.csv", index=False
    )

    target = result[result["users"] == 50].iloc[0]

    passed = bool(
        target["p95_seconds"] <= 1.0
        and target["errors"] == 0
    )

    report = {
        "network": "localhost",
        "active_listings": 10,
        "synthetic_fixtures": True,
        "expected_search_results": 6,
        "series_per_level": SERIES,
        "requests_per_user": REQUESTS_PER_USER,
        "total_requests": len(df),
        "successful_requests": int(df["success"].sum()),
        "target_users": 50,
        "target_p95_seconds": 1.0,
        "actual_p95_seconds": (
            float(target["p95_seconds"])
            if pd.notna(target["p95_seconds"])
            else None
        ),
        "errors_at_50_users": int(target["errors"]),
        "nfr08_passed": passed,
        "latency_scope": "successful HTTP requests",
        "timeout_seconds": 60,
        "completed": True
    }

    (OUT / "e03_summary.json").write_text(
        json.dumps(report, indent=2, allow_nan=False),
        encoding="utf-8"
    )

    fig, ax = plt.subplots(figsize=(8, 5))

    ax.plot(
        result["users"], result["p50_seconds"],
        marker="o", label="p50"
    )

    ax.plot(
        result["users"], result["p95_seconds"],
        marker="s", label="p95"
    )

    ax.axhline(
        1, color="red", linestyle="--",
        label="NFR-08: 1 s"
    )

    ax.set_xticks(LEVELS)
    ax.set_xlabel("Concurrent users")
    ax.set_ylabel("Response time, s")
    ax.set_title("API search latency")
    ax.grid(alpha=0.25)
    ax.legend()

    fig.tight_layout()
    fig.savefig(
        FIG / "e03_latency.png", dpi=180
    )
    plt.close(fig)

    fig, ax = plt.subplots(figsize=(8, 5))

    ax.plot(
        result["users"], result["successful_rps"],
        marker="o", color="#24577a"
    )

    ax.set_xticks(LEVELS)
    ax.set_xlabel("Concurrent users")
    ax.set_ylabel("Successful requests/s")
    ax.set_title("API search throughput")
    ax.grid(alpha=0.25)

    fig.tight_layout()
    fig.savefig(
        FIG / "e03_throughput.png", dpi=180
    )
    plt.close(fig)

    assert len(df) == 18000

    print("\n", result.round(4).to_string(index=False))
    print(json.dumps(report, indent=2))
    print("E03 COMPLETED")


if __name__ == "__main__":
    asyncio.run(main())
