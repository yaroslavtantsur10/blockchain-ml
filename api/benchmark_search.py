import csv
import json
import time

from pathlib import Path
from concurrent.futures import ThreadPoolExecutor

import httpx
import numpy as np


URL = "http://127.0.0.1:8000/api/listings"

USERS = 10
ROUNDS = 10

OUTPUT = Path("reports/lr3/api")


def measure(client, round_id, request_id):

    started = time.perf_counter()

    response = client.get(
        URL,
        params={"tag": "architecture"}
    )

    elapsed = time.perf_counter() - started

    assert response.status_code == 200
    assert response.json()["total"] == 1

    return {
        "round": round_id,
        "request": request_id,
        "status": response.status_code,
        "seconds": elapsed
    }


def main():

    rows = []

    with httpx.Client(
        timeout=30,
        limits=httpx.Limits(
            max_connections=USERS,
            max_keepalive_connections=USERS
        )
    ) as client:

        for i in range(3):
            measure(client, 0, i)

        started = time.perf_counter()

        with ThreadPoolExecutor(
            max_workers=USERS
        ) as executor:

            for round_id in range(1, ROUNDS + 1):

                futures = [
                    executor.submit(
                        measure,
                        client,
                        round_id,
                        request_id
                    )
                    for request_id in range(1, USERS + 1)
                ]

                rows.extend(
                    future.result()
                    for future in futures
                )

                print(
                    "ROUND",
                    round_id,
                    "COMPLETED"
                )

        total_time = time.perf_counter() - started

    values = np.array([
        row["seconds"]
        for row in rows
    ])

    summary = {
        "network": "hardhat",
        "concurrentUsers": USERS,
        "rounds": ROUNDS,
        "requests": len(rows),
        "successfulRequests": len(rows),
        "activeListings": 1,
        "meanSeconds": float(np.mean(values)),
        "medianSeconds": float(np.median(values)),
        "p95Seconds": float(np.percentile(values, 95)),
        "minSeconds": float(np.min(values)),
        "maxSeconds": float(np.max(values)),
        "totalSeconds": total_time,
        "requestsPerSecond": len(rows) / total_time,
        "targetP95Seconds": 1.0,
        "nfr06Passed": bool(
            np.percentile(values, 95) <= 1.0
        )
    }

    OUTPUT.mkdir(
        parents=True,
        exist_ok=True
    )

    with (OUTPUT / "search_benchmark.csv").open(
        "w",
        newline="",
        encoding="utf-8"
    ) as file:

        writer = csv.DictWriter(
            file,
            fieldnames=list(rows[0])
        )

        writer.writeheader()
        writer.writerows(rows)

    (OUTPUT / "search_benchmark.json").write_text(
        json.dumps(summary, indent=2),
        encoding="utf-8"
    )

    print(json.dumps(summary, indent=2))

    print("SEARCH BENCHMARK COMPLETED")


if __name__ == "__main__":
    main()
