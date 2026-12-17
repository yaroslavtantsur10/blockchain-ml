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
MODEL = "nvidia/segformer-b0-finetuned-ade-512-512"

device = torch.device(
    "cuda" if torch.cuda.is_available() else "cpu"
)

print("Device:", device)

if device.type == "cuda":
    print("GPU:", torch.cuda.get_device_name(0))

processor = SegformerImageProcessor.from_pretrained(MODEL)

model = SegformerForSemanticSegmentation.from_pretrained(
    MODEL
).to(device).eval()

manifest = pd.read_csv(
    ROOT / "data/processed/manifest.csv"
)

sample = manifest[
    manifest["split"] == "train"
].sample(n=32, random_state=42)

images = [
    load_image(ROOT / path)
    for path in sample["image_path"]
]

for batch_size in [1, 2, 4, 8]:
    print(f"\nBATCH SIZE: {batch_size}")

    try:
        if device.type == "cuda":
            torch.cuda.empty_cache()
            torch.cuda.reset_peak_memory_stats()

        started = time.perf_counter()
        processed = 0

        with torch.inference_mode():
            for offset in range(0, len(images), batch_size):
                batch = images[offset:offset + batch_size]

                inputs = processor(
                    images=batch,
                    size={"height": 256, "width": 256},
                    return_tensors="pt"
                ).to(device)

                logits = model(**inputs).logits

                masks = logits.argmax(dim=1).cpu().numpy()

                assert np.isfinite(masks).all()
                assert masks.min() >= 0
                assert masks.max() < 150

                processed += len(batch)

                del inputs, logits, masks

        if device.type == "cuda":
            torch.cuda.synchronize()

        elapsed = time.perf_counter() - started
        speed = processed / elapsed

        print("Images:", processed)
        print("Seconds:", round(elapsed, 3))
        print("Images/sec:", round(speed, 2))
        print(
            "Estimated full dataset minutes:",
            round(len(manifest) / speed / 60, 2)
        )

        if device.type == "cuda":
            print(
                "Peak allocated VRAM MB:",
                round(
                    torch.cuda.max_memory_allocated()
                    / 1024 ** 2, 2
                )
            )

        print("BATCH TEST PASSED")

    except torch.cuda.OutOfMemoryError:
        print("NOT ENOUGH GPU MEMORY")
        if device.type == "cuda":
            torch.cuda.empty_cache()
        break

print("\nBENCHMARK FINISHED")
