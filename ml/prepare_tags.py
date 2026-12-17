import hashlib
import json
import time
from pathlib import Path

import numpy as np
import pandas as pd
import torch

from transformers import (
    SegformerImageProcessor,
    SegformerForSemanticSegmentation
)

from features import load_image

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data/processed"
REPORT = ROOT / "reports/lr3/data"

MODEL = "nvidia/segformer-b0-finetuned-ade-512-512"
REVISION = "489d5cd81a0b59fab9b7ea758d3548ebe99677da"
BATCH_SIZE = 8
IMAGE_SIZE = 256

TAG_CLASSES = {
    "water": [
        "water", "sea", "river", "lake", "waterfall"
    ],
    "vegetation": [
        "tree", "grass", "plant", "field", "flower", "palm"
    ],
    "sky": ["sky"],
    "architecture": [
        "building", "house", "skyscraper", "tower", "bridge"
    ],
    "road": [
        "road", "sidewalk", "path", "runway", "dirt track"
    ],
    "rocks": ["rock"],
    "urban": [
        "building", "skyscraper", "road", "sidewalk",
        "streetlight", "traffic light"
    ]
}

THRESHOLDS = {
    "water": 0.05,
    "vegetation": 0.05,
    "snow_ice": 0.08,
    "sky": 0.05,
    "architecture": 0.05,
    "road": 0.05,
    "rocks": 0.03,
    "urban": 0.10
}

TAGS = list(THRESHOLDS)

device = torch.device(
    "cuda" if torch.cuda.is_available() else "cpu"
)

print("Device:", device)

processor = SegformerImageProcessor.from_pretrained(MODEL, revision=REVISION)

model = SegformerForSemanticSegmentation.from_pretrained(
    MODEL, revision=REVISION
).to(device).eval()

label_ids = {
    name.strip(): int(index)
    for index, name in model.config.id2label.items()
}

tag_ids = {
    tag: [label_ids[name] for name in names]
    for tag, names in TAG_CLASSES.items()
}

natural_ids = [
    label_ids[name]
    for name in ["mountain", "rock", "earth", "hill", "land"]
]

manifest = pd.read_csv(DATA / "manifest.csv")
records = manifest.to_dict("records")

rows = []
started = time.perf_counter()

print("Images:", len(records))
print("Batch size:", BATCH_SIZE)
print("Starting automatic annotation...", flush=True)

if device.type == "cuda":
    torch.cuda.reset_peak_memory_stats()

with torch.inference_mode():
    for offset in range(0, len(records), BATCH_SIZE):
        batch = records[offset:offset + BATCH_SIZE]

        images = [
            load_image(ROOT / record["image_path"])
            for record in batch
        ]

        inputs = processor(
            images=images,
            size={
                "height": IMAGE_SIZE,
                "width": IMAGE_SIZE
            },
            return_tensors="pt"
        ).to(device)

        logits = model(**inputs).logits

        masks = torch.nn.functional.interpolate(
            logits,
            size=(IMAGE_SIZE, IMAGE_SIZE),
            mode="bilinear",
            align_corners=False
        ).argmax(dim=1).cpu().numpy()

        for record, image, mask in zip(
            batch, images, masks
        ):
            coverage = {}

            for tag, ids in tag_ids.items():
                coverage[tag] = float(
                    np.isin(mask, ids).mean()
                )

            hsv = np.asarray(
                image.resize(
                    (IMAGE_SIZE, IMAGE_SIZE)
                ).convert("HSV"),
                dtype=np.float32
            ) / 255.0

            natural = np.isin(mask, natural_ids)

            snow_candidate = (
                (hsv[:, :, 1] < 0.22)
                & (hsv[:, :, 2] > 0.75)
                & natural
            )

            coverage["snow_ice"] = float(
                snow_candidate.mean()
            )

            labels = {
                tag: int(
                    coverage[tag] >= THRESHOLDS[tag]
                )
                for tag in TAGS
            }

            rows.append({
                "image_hash": record["image_hash"],
                "split": record["split"],
                "category": record["category"],
                **labels,
                **{
                    f"{tag}_coverage": coverage[tag]
                    for tag in TAGS
                },
                "tag_count": sum(labels.values()),
                "annotation_source": "pseudo_label"
            })

        processed = len(rows)

        if (
            processed % 1000 == 0
            or processed == len(records)
        ):
            elapsed = time.perf_counter() - started

            print(
                f"Processed {processed}/{len(records)} "
                f"({elapsed:.1f} seconds)",
                flush=True
            )

        del inputs, logits, masks

df = pd.DataFrame(rows)

assert len(df) == len(manifest)
assert df["image_hash"].is_unique
assert not df.isna().any().any()
assert df[TAGS].isin([0, 1]).all().all()
assert df["tag_count"].between(0, 8).all()

output = DATA / "tags.csv"
df.to_csv(output, index=False)

counts = df.groupby("split")[TAGS].sum()
counts.loc["TOTAL"] = counts.sum(axis=0)

counts.to_csv(REPORT / "tag_counts.csv")

distribution = df["tag_count"].value_counts().sort_index()
distribution.to_csv(
    REPORT / "tag_count_distribution.csv",
    header=["images"]
)

summary = {
    "images": len(df),
    "model": MODEL,
    "model_revision": getattr(
        model.config, "_commit_hash", None
    ),
    "device": str(device),
    "batch_size": BATCH_SIZE,
    "image_size": IMAGE_SIZE,
    "annotation_source": "automatic_pseudo_labels",
    "tag_classes": TAG_CLASSES,
    "thresholds": THRESHOLDS,
    "snow_ice_method": "natural_region_hsv_heuristic",
    "mean_tags_per_image": float(
        df["tag_count"].mean()
    ),
    "images_without_tags": int(
        (df["tag_count"] == 0).sum()
    ),
    "images_with_multiple_tags": int(
        (df["tag_count"] >= 2).sum()
    ),
    "processing_seconds": round(
        time.perf_counter() - started, 3
    ),
    "tags_sha256": hashlib.sha256(
        output.read_bytes()
    ).hexdigest(),
    "manual_validation_completed": False,
    "structural_validation_passed": True
}

if device.type == "cuda":
    summary["peak_vram_mib"] = round(
        torch.cuda.max_memory_allocated() / 1024**2,
        2
    )

(REPORT / "tag_summary.json").write_text(
    json.dumps(summary, indent=2),
    encoding="utf-8"
)

print("\nTAG COUNTS")
print(counts.to_string())

print("\nTAG COUNT DISTRIBUTION")
print(distribution.to_string())

print("\nTAG ANNOTATION SUMMARY")
print(json.dumps(summary, indent=2))

print("\nAUTOMATIC TAG ANNOTATION PASSED")
