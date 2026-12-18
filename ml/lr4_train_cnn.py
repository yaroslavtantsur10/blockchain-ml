import argparse
import os
import json
import random
import time
from pathlib import Path

import numpy as np
import pandas as pd
import torch

from torch import nn
from torch.utils.data import DataLoader
from scipy.stats import spearmanr
from sklearn.metrics import (
    accuracy_score,
    balanced_accuracy_score,
    f1_score,
    average_precision_score,
    hamming_loss,
    mean_absolute_error,
    mean_squared_error
)

from cnn import PhotoCNN
from cnn_dataset import PhotoDataset, TAGS

ROOT = Path(__file__).resolve().parents[1]
MODELS = ROOT / "data/storage/lr4_e05_models" / ("seed_" + os.environ["LR4_SEED"])
REPORT = ROOT / "reports/lr4/ml/retraining" / ("seed_" + os.environ["LR4_SEED"])

MODELS.mkdir(parents=True, exist_ok=True)
REPORT.mkdir(parents=True, exist_ok=True)

SEED = int(os.environ["LR4_SEED"])
BATCH_SIZE = 32
EPOCHS = 10
LR = 0.001

parser = argparse.ArgumentParser()

parser.add_argument(
    "--task",
    choices=["category", "tags", "quality", "all"],
    default="all"
)

args = parser.parse_args()

device = torch.device(
    "cuda" if torch.cuda.is_available()
    else "cpu"
)

print("Device:", device, flush=True)

if device.type == "cuda":
    print("GPU:", torch.cuda.get_device_name(0))

torch.backends.cudnn.benchmark = False
torch.backends.cudnn.deterministic = True


def synchronize():
    if device.type == "cuda":
        torch.cuda.synchronize()


def calculate_metrics(task, y, prob):

    if task == "category":
        pred = prob.argmax(axis=1)

        return {
            "accuracy": float(
                accuracy_score(y, pred)
            ),
            "macro_f1": float(
                f1_score(y, pred, average="macro")
            ),
            "balanced_accuracy": float(
                balanced_accuracy_score(y, pred)
            )
        }

    if task == "tags":
        pred = (prob >= 0.5).astype(int)

        return {
            "micro_f1": float(f1_score(
                y, pred,
                average="micro",
                zero_division=0
            )),
            "macro_f1": float(f1_score(
                y, pred,
                average="macro",
                zero_division=0
            )),
            "mean_average_precision": float(
                average_precision_score(
                    y, prob, average="macro"
                )
            ),
            "hamming_loss": float(
                hamming_loss(y, pred)
            ),
            "exact_match_accuracy": float(
                accuracy_score(y, pred)
            )
        }

    y = y * 100
    prob = prob * 100

    return {
        "mae": float(
            mean_absolute_error(y, prob)
        ),
        "rmse": float(np.sqrt(
            mean_squared_error(y, prob)
        )),
        "spearman": float(
            spearmanr(y, prob).statistic
        )
    }


def run_epoch(model, loader, criterion, task,
              optimizer=None):

    training = optimizer is not None
    model.train(training)

    total_loss = 0.0
    total = 0
    targets = []
    probabilities = []
    inference_seconds = 0.0

    with torch.set_grad_enabled(training):

        for x, y in loader:

            x = x.to(device)
            y = y.to(device)

            if training:
                optimizer.zero_grad(set_to_none=True)
            else:
                synchronize()
                started = time.perf_counter()

            output = model(x)

            if task == "quality":
                output = output.squeeze(1).sigmoid()

            loss = criterion(output, y)

            if not torch.isfinite(loss).item():
                raise RuntimeError("Non-finite loss")

            if training:
                loss.backward()
                optimizer.step()

            if task == "category":
                prob = output.softmax(dim=1)

            elif task == "tags":
                prob = output.sigmoid()

            else:
                prob = output

            if not training:
                synchronize()
                inference_seconds += (
                    time.perf_counter() - started
                )

            total_loss += loss.item() * len(x)
            total += len(x)

            targets.append(
                y.detach().cpu().numpy()
            )

            probabilities.append(
                prob.detach().cpu().numpy()
            )

    y = np.concatenate(targets)
    prob = np.concatenate(probabilities)

    return (
        total_loss / total,
        y,
        prob,
        inference_seconds
    )


def train_task(task, outputs):

    random.seed(SEED)
    np.random.seed(SEED)
    torch.manual_seed(SEED)

    if device.type == "cuda":
        torch.cuda.manual_seed_all(SEED)
        torch.cuda.empty_cache()
        torch.cuda.reset_peak_memory_stats()

    train = PhotoDataset(task, "train")
    val = PhotoDataset(task, "validation")

    assert set(
        r["image_hash"] for r in train.records
    ).isdisjoint(
        r["image_hash"] for r in val.records
    )

    generator = torch.Generator()
    generator.manual_seed(SEED)

    train_loader = DataLoader(
        train,
        batch_size=BATCH_SIZE,
        shuffle=True,
        generator=generator,
        num_workers=0
    )

    val_loader = DataLoader(
        val,
        batch_size=BATCH_SIZE,
        shuffle=False,
        num_workers=0
    )

    model = PhotoCNN(outputs).to(device)

    optimizer = torch.optim.Adam(
        model.parameters(), lr=LR
    )

    if task == "category":
        criterion = nn.CrossEntropyLoss()

    elif task == "tags":
        criterion = nn.BCEWithLogitsLoss()

    else:
        criterion = nn.MSELoss()

    path = MODELS / f"cnn_{task}.pt"
    history = []

    best_score = -float("inf")
    best_epoch = 0
    training_seconds = 0.0

    print(f"\nTRAINING CNN: {task}", flush=True)
    print("Train:", len(train))
    print("Validation:", len(val))

    for epoch in range(1, EPOCHS + 1):

        epoch_started = time.perf_counter()

        synchronize()
        started = time.perf_counter()

        train_loss, yt, pt, _ = run_epoch(
            model, train_loader,
            criterion, task, optimizer
        )

        synchronize()

        training_seconds += (
            time.perf_counter() - started
        )

        val_loss, yv, pv, _ = run_epoch(
            model, val_loader,
            criterion, task
        )

        tm = calculate_metrics(task, yt, pt)
        vm = calculate_metrics(task, yv, pv)

        metric = (
            "mae" if task == "quality"
            else "macro_f1"
        )

        score = vm[metric]

        if task == "quality":
            score = -score

        if score > best_score:

            best_score = score
            best_epoch = epoch

            torch.save({
                "task": task,
                "outputs": outputs,
                "epoch": epoch,
                "state_dict": model.state_dict(),
                "image_size": 128,
                "tag_order": TAGS,
                "seed": SEED
            }, path)

        row = {
            "epoch": epoch,
            "train_loss": train_loss,
            "val_loss": val_loss,
            "epoch_seconds":
                time.perf_counter() - epoch_started
        }

        row.update({
            f"train_{k}": v
            for k, v in tm.items()
        })

        row.update({
            f"val_{k}": v
            for k, v in vm.items()
        })

        history.append(row)

        pd.DataFrame(history).to_csv(
            REPORT / f"cnn_{task}_history.csv",
            index=False
        )

        print(
            f"Epoch {epoch:02d}/{EPOCHS} | "
            f"train_loss={train_loss:.4f} | "
            f"val_loss={val_loss:.4f} | "
            f"val_{metric}={vm[metric]:.4f} | "
            f"time={row['epoch_seconds']:.1f}s | "
            f"best_epoch={best_epoch}",
            flush=True
        )

    checkpoint = torch.load(
        path,
        map_location=device,
        weights_only=True
    )

    model.load_state_dict(
        checkpoint["state_dict"]
    )

    _, y, prob, prediction_seconds = run_epoch(
        model, val_loader, criterion, task
    )

    metrics = calculate_metrics(task, y, prob)

    assert np.isclose(
        metrics[metric],
        history[best_epoch - 1][f"val_{metric}"],
        atol=1e-5
    )

    info = {
        "model": f"cnn_{task}",
        "training_samples": len(train),
        "validation_samples": len(val),
        "epochs": EPOCHS,
        "best_epoch": best_epoch,
        "batch_size": BATCH_SIZE,
        "learning_rate": LR,
        "random_state": SEED,
        "device": str(device),
        "parameters": sum(
            p.numel() for p in model.parameters()
        ),
        "training_seconds": training_seconds,
        "prediction_seconds": prediction_seconds,
        "prediction_ms_per_image":
            prediction_seconds / len(val) * 1000,
        "model_size_bytes": path.stat().st_size,
        "serialization_check_passed": True,
        "evaluation_split": "validation",
        "test_evaluated": False,
        **metrics
    }

    if device.type == "cuda":
        info["peak_allocated_vram_mb"] = (
            torch.cuda.max_memory_allocated()
            / 1024 ** 2
        )

    predictions = pd.DataFrame({
        "image_hash": [
            r["image_hash"] for r in val.records
        ]
    })

    if task == "category":

        predictions["true_category"] = y
        predictions["predicted_category"] = (
            prob.argmax(axis=1)
        )

        for i in range(outputs):
            predictions[f"prob_{i}"] = prob[:, i]

    elif task == "tags":

        info["target_source"] = (
            "automatic_pseudo_labels"
        )

        for i, tag in enumerate(TAGS):
            predictions[f"{tag}_true"] = y[:, i]
            predictions[f"{tag}_pred"] = (
                prob[:, i] >= 0.5
            ).astype(int)
            predictions[f"{tag}_prob"] = prob[:, i]

    else:

        info["target_source"] = (
            "synthetic_relative_quality"
        )

        predictions["distortion"] = [
            r["distortion"] for r in val.records
        ]

        predictions["severity"] = [
            r["severity"] for r in val.records
        ]

        predictions["quality_target"] = y * 100
        predictions["predicted_quality"] = prob * 100

    predictions.to_csv(
        REPORT / f"cnn_{task}_predictions.csv",
        index=False
    )

    (REPORT / f"cnn_{task}_metrics.json").write_text(
        json.dumps(info, indent=2, allow_nan=False),
        encoding="utf-8"
    )

    print(json.dumps(info, indent=2))
    print(f"CNN {task.upper()} TRAINING PASSED")

    return info


tasks = {
    "category": 6,
    "tags": 8,
    "quality": 1
}

for task, outputs in tasks.items():

    if args.task in ["all", task]:
        train_task(task, outputs)

results = []

for task in tasks:

    path = REPORT / f"cnn_{task}_metrics.json"

    if path.exists():
        results.append(
            json.loads(path.read_text(encoding="utf-8"))
        )

pd.DataFrame(results).to_csv(
    REPORT / "cnn_metrics.csv",
    index=False
)

(REPORT / "cnn_metrics.json").write_text(
    json.dumps({
        "test_evaluated": False,
        "models": results
    }, indent=2, allow_nan=False),
    encoding="utf-8"
)

if len(results) == 3:
    print("\nALL CNN MODELS TRAINED")
    print("CNN TRAINING PASSED")
