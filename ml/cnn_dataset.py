from pathlib import Path

import numpy as np
import pandas as pd
import torch

from PIL import Image
from torch.utils.data import Dataset

from features import load_image
from distortions import distort

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data/processed"

TAGS = [
    "water", "vegetation", "snow_ice", "sky",
    "architecture", "road", "rocks", "urban"
]


class PhotoDataset(Dataset):

    def __init__(self, task, split):
        self.task = task

        if task == "quality":
            columns = [
                "image_hash", "image_path",
                "split", "distortion",
                "severity", "quality_target", "seed"
            ]

            df = pd.read_csv(
                DATA / "quality_features.csv",
                usecols=columns
            )

        else:
            df = pd.read_csv(
                DATA / "manifest.csv"
            )

            if task == "tags":
                tags = pd.read_csv(
                    DATA / "tags.csv"
                )

                df = df.merge(
                    tags[["image_hash", *TAGS]],
                    on="image_hash",
                    validate="one_to_one"
                )

        self.records = df[
            df["split"] == split
        ].to_dict("records")

    def __len__(self):
        return len(self.records)

    def __getitem__(self, index):
        row = self.records[index]

        image = load_image(
            ROOT / row["image_path"]
        )

        if self.task == "quality":
            image = distort(
                image,
                row["distortion"],
                int(row["severity"]),
                int(row["seed"])
            )

        image = image.resize(
            (128, 128),
            Image.Resampling.BILINEAR
        )

        array = np.asarray(
            image, dtype=np.float32
        ) / 255.0

        x = torch.from_numpy(
            array.transpose(2, 0, 1).copy()
        )

        if self.task == "category":
            y = torch.tensor(
                row["category_id"],
                dtype=torch.long
            )

        elif self.task == "tags":
            y = torch.tensor(
                [row[tag] for tag in TAGS],
                dtype=torch.float32
            )

        else:
            y = torch.tensor(
                row["quality_target"] / 100.0,
                dtype=torch.float32
            )

        return x, y
