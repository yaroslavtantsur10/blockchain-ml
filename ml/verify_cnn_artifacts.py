import json
from pathlib import Path

import pandas as pd
import torch

for task in ["category", "tags", "quality"]:
    checkpoint = torch.load(
        f"ml/models/cnn_{task}.pt",
        map_location="cpu",
        weights_only=True
    )

    metrics = json.loads(
        Path(
            f"reports/lr3/models/cnn_{task}_metrics.json"
        ).read_text(encoding="utf-8")
    )

    history = pd.read_csv(
        f"reports/lr3/models/cnn_{task}_history.csv"
    )

    assert len(history) == 10
    assert checkpoint["epoch"] == metrics["best_epoch"]
    assert checkpoint["task"] == task

    print(
        task,
        "| epochs:", len(history),
        "| best epoch:", checkpoint["epoch"],
        "| CONSISTENCY PASSED"
    )

print("ALL CNN ARTIFACTS VERIFIED")
