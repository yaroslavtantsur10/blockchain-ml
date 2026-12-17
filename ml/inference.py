import argparse
import hashlib
import json
import time
from io import BytesIO
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import torch

from PIL import Image, ImageOps

from cnn import PhotoCNN
from features import extract_features

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / "reports/lr3/models/model_manifest.json"

MAX_IMAGE_BYTES = 20 * 1024 * 1024
MAX_IMAGE_PIXELS = 25000000


def sha256(data):
    return hashlib.sha256(data).hexdigest()


class PhotoChainML:

    def __init__(self, device=None):

        self.device = torch.device(
            device or (
                "cuda" if torch.cuda.is_available()
                else "cpu"
            )
        )

        manifest_bytes = MANIFEST.read_bytes()

        self.manifest = json.loads(
            manifest_bytes.decode("utf-8-sig")
        )

        self.model_hash = "0x" + sha256(manifest_bytes)
        self.version = self.manifest["version"]

        self.categories = self.manifest["categories"]
        self.tags = self.manifest["tags"]
        self.columns = self.manifest["feature_columns"]

        self.threshold = self.manifest["tag_threshold"]
        self.image_size = self.manifest["image_size"]

        if self.manifest["is_stub"]:
            raise RuntimeError("Stub model is not allowed")

        for name, expected in self.manifest["dependencies"].items():

            actual = sha256(
                (ROOT / name).read_bytes()
            )

            if actual != expected:
                raise RuntimeError(
                    f"Dependency hash mismatch: {name}"
                )

        for task, item in self.manifest["models"].items():

            path = ROOT / item["file"]

            if sha256(path.read_bytes()) != item["sha256"]:
                raise RuntimeError(
                    f"Model hash mismatch: {task}"
                )

        self.category_model = self.load_cnn(
            "category", len(self.categories)
        )

        self.tags_model = self.load_cnn(
            "tags", len(self.tags)
        )

        self.quality_model = joblib.load(
            ROOT / self.manifest["models"]["quality"]["file"]
        )

        if self.quality_model.n_features_in_ != len(self.columns):
            raise RuntimeError("Invalid quality feature count")

        if hasattr(self.quality_model, "feature_names_in_"):

            if list(self.quality_model.feature_names_in_) != self.columns:
                raise RuntimeError("Invalid feature order")

        self.quality_model.n_jobs = 1

    def load_cnn(self, task, outputs):

        path = ROOT / self.manifest["models"][task]["file"]

        checkpoint = torch.load(
            path,
            map_location=self.device,
            weights_only=True
        )

        if checkpoint["task"] != task:
            raise RuntimeError("Invalid checkpoint task")

        if checkpoint["outputs"] != outputs:
            raise RuntimeError("Invalid CNN output count")

        if checkpoint["image_size"] != self.image_size:
            raise RuntimeError("Invalid CNN image size")

        if checkpoint["tag_order"] != self.tags:
            raise RuntimeError("Invalid CNN tag order")

        model = PhotoCNN(outputs).to(self.device)

        model.load_state_dict(
            checkpoint["state_dict"]
        )

        model.eval()

        return model

    def analyze_bytes(self, data):

        started = time.perf_counter()

        if not data:
            raise ValueError("Empty image")

        if len(data) > MAX_IMAGE_BYTES:
            raise ValueError("Image exceeds 20 MB")

        image_hash = "0x" + sha256(data)

        with Image.open(BytesIO(data)) as source:

            if source.format not in ["JPEG", "PNG", "WEBP"]:
                raise ValueError("Unsupported image format")

            if source.width * source.height > MAX_IMAGE_PIXELS:
                raise ValueError("Image dimensions are too large")

            image = ImageOps.exif_transpose(
                source
            ).convert("RGB")

        resized = image.resize(
            (self.image_size, self.image_size),
            Image.Resampling.BILINEAR
        )

        array = np.asarray(
            resized, dtype=np.float32
        ) / 255.0

        x = torch.from_numpy(
            array.transpose(2, 0, 1).copy()
        ).unsqueeze(0).to(self.device)

        with torch.inference_mode():

            category_probs = (
                self.category_model(x)
                .softmax(dim=1)[0]
                .cpu().numpy()
            )

            tag_probs = (
                self.tags_model(x)
                .sigmoid()[0]
                .cpu().numpy()
            )

        category_id = int(category_probs.argmax())

        category = self.categories[category_id]

        tags = [
            tag for tag, probability
            in zip(self.tags, tag_probs)
            if probability >= self.threshold
        ]

        tags_mask = 1 << category_id

        for index, tag in enumerate(self.tags):

            if tag in tags:
                tags_mask |= 1 << (index + 6)

        features = extract_features(image)

        if set(features) != set(self.columns):
            raise RuntimeError("Feature schema mismatch")

        frame = pd.DataFrame(
            [[features[c] for c in self.columns]],
            columns=self.columns
        )

        if not np.isfinite(frame.to_numpy()).all():
            raise ValueError("Invalid image features")

        if hasattr(self.quality_model, "feature_names_in_"):
            quality_input = frame
        else:
            quality_input = frame.to_numpy()

        quality_raw = float(np.clip(
            self.quality_model.predict(quality_input)[0],
            0, 100
        ))

        quality = int(round(quality_raw))

        confidence = int(round(
            float(category_probs[category_id]) * 10000
        ))

        category_bits = tags_mask & 63

        assert 0 < tags_mask < 16384
        assert category_bits.bit_count() == 1
        assert 0 <= quality <= 100
        assert 0 <= confidence <= 10000

        elapsed = time.perf_counter() - started

        return {
            "imageHash": image_hash,
            "modelHash": self.model_hash,
            "modelVersion": self.version,
            "category": category,
            "tags": tags,
            "tagsMask": tags_mask,
            "quality": quality,
            "qualityRaw": quality_raw,
            "confidence": confidence,
            "confidencePercent": confidence / 100,
            "categoryProbabilities": {
                name: float(value)
                for name, value
                in zip(self.categories, category_probs)
            },
            "tagProbabilities": {
                name: float(value)
                for name, value
                in zip(self.tags, tag_probs)
            },
            "qualityFactors": {
                name: float(features[name])
                for name in [
                    "brightness",
                    "contrast",
                    "sharpness",
                    "edge_density",
                    "dark_fraction",
                    "bright_fraction"
                ]
            },
            "qualityTarget": "synthetic_relative_quality",
            "device": str(self.device),
            "inferenceSeconds": elapsed,
            "isStub": False
        }

    def analyze_file(self, path):

        return self.analyze_bytes(
            Path(path).read_bytes()
        )


if __name__ == "__main__":

    parser = argparse.ArgumentParser()

    parser.add_argument("image")
    parser.add_argument("--device", default=None)

    args = parser.parse_args()

    engine = PhotoChainML(args.device)

    result = engine.analyze_file(args.image)

    print(json.dumps(
        result, indent=2, allow_nan=False
    ))
