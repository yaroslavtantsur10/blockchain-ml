import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REPORT = ROOT / "reports/lr3/models"

selection = json.loads(
    (REPORT / "selected_models.json")
    .read_text(encoding="utf-8-sig")
)

files = {}

for task in ["category", "tags", "quality"]:

    item = selection[task]
    path = ROOT / item["file"]

    digest = hashlib.sha256(
        path.read_bytes()
    ).hexdigest()

    assert digest == item["sha256"]

    files[task] = {
        "model": item["model"],
        "file": item["file"],
        "sha256": digest,
        "size_bytes": path.stat().st_size
    }

    print("VERIFIED:", task, digest)

dependencies = {}

for name in [
    "ml/cnn.py",
    "ml/features.py", "ml/inference.py",
    "requirements.txt"
]:

    path = ROOT / name

    dependencies[name] = hashlib.sha256(
        path.read_bytes()
    ).hexdigest()

baseline = json.loads(
    (REPORT / "baseline_metrics.json")
    .read_text(encoding="utf-8-sig")
)

manifest = {
    "name": "PhotoChain ML",
    "version": "1.0.0",
    "is_stub": False,
    "random_state": 42,
    "models": files,
    "dependencies": dependencies,
    "image_size": 128,
    "tag_threshold": 0.5,
    "categories": [
        "buildings", "forest", "glacier",
        "mountain", "sea", "street"
    ],
    "tags": [
        "water", "vegetation", "snow_ice",
        "sky", "architecture", "road",
        "rocks", "urban"
    ],
    "feature_columns": baseline["feature_columns"],
    "quality_range": [0, 100],
    "quality_target": "synthetic_relative_quality"
}

assert len(manifest["feature_columns"]) == 157

path = REPORT / "model_manifest.json"

path.write_bytes(
    json.dumps(
        manifest,
        indent=2,
        sort_keys=True,
        ensure_ascii=True
    ).encode("utf-8")
)

digest = hashlib.sha256(
    path.read_bytes()
).hexdigest()

print("\nModel version:", manifest["version"])
print("Manifest SHA256:", "0x" + digest)
print("MODEL MANIFEST CREATED")
