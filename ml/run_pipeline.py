import argparse
import hashlib
import json
import shutil
import subprocess
import sys
from pathlib import Path
from datetime import datetime

ROOT = Path(__file__).resolve().parents[1]

EXPECTED_HASH = (
    "649e8c56a2e9380c16e884b50025f33d3"
    "d079831d76dd8d36af04213ab392661"
)

STEPS = [
    ["prepare_data.py"],
    ["extract_features.py"],
    ["prepare_tags.py"],
    ["prepare_quality.py"],
    ["evaluate_tags.py"],
    ["train_baseline.py"],
    ["train_random_forest.py"],
    ["train_cnn.py", "--task", "all"],
    ["train_cnn_tuned.py", "--task", "category"],
    ["train_cnn_tuned.py", "--task", "tags"],
    ["tune_rf_quality.py"],
    ["verify_tuning.py"],
    ["evaluate_test.py"],
    ["evaluate_statistics.py"],
    ["plot_results.py"],
    ["create_model_manifest.py"],
    ["verify_inference.py"]
]


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def verify():
    manifest_path = (
        ROOT / "reports/lr3/models/model_manifest.json"
    )

    assert digest(manifest_path) == EXPECTED_HASH

    manifest = json.loads(
        manifest_path.read_text(encoding="utf-8")
    )

    for task, item in manifest["models"].items():
        path = ROOT / item["file"]

        assert digest(path) == item["sha256"]
        assert path.stat().st_size == item["size_bytes"]

        print("MODEL VERIFIED:", task)

    for name, expected in manifest["dependencies"].items():
        assert digest(ROOT / name) == expected
        print("DEPENDENCY VERIFIED:", name)

    image = ROOT / "data/raw/seg_pred/seg_pred/10004.jpg"

    subprocess.run(
        [
            sys.executable,
            str(ROOT / "ml/inference.py"),
            str(image)
        ],
        cwd=ROOT,
        check=True
    )

    print("REGISTERED MODEL HASH VERIFIED")
    print("PIPELINE VERIFICATION PASSED")


def show_plan():
    for index, step in enumerate(STEPS, 1):
        print(f"{index:02d}.", " ".join(step))


def reproduce():
    target = ROOT.parent / (
        "photochain-reproduction-" +
        datetime.now().strftime("%Y%m%d-%H%M%S")
    )

    target.mkdir(exist_ok=False)

    shutil.copytree(
        ROOT / "ml",
        target / "ml",
        ignore=shutil.ignore_patterns(
            "models", "__pycache__"
        )
    )

    shutil.copytree(
        ROOT / "data/raw",
        target / "data/raw"
    )

    shutil.copy2(
        ROOT / "requirements.txt",
        target / "requirements.txt"
    )

    for folder in [
        "data/processed",
        "ml/models",
        "reports/lr3/data",
        "reports/lr3/models",
        "reports/lr3/test",
        "reports/lr3/figures",
        "reports/lr3/inference"
    ]:
        (target / folder).mkdir(
            parents=True,
            exist_ok=True
        )

    for name in [
        "manual_tags.csv",
        "manual_sample.csv"
    ]:
        shutil.copy2(
            ROOT / "reports/lr3/data" / name,
            target / "reports/lr3/data" / name
        )

    print("Reproduction directory:", target)

    for index, step in enumerate(STEPS, 1):

        if step[0] == "verify_tuning.py":
            subprocess.run(
                [
                    sys.executable,
                    str(target / "ml/select_models.py"), "--write"
                ],
                cwd=target,
                check=True
            )

        if step[0] == "evaluate_test.py":
            selected = json.loads(
                (target / "reports/lr3/models/selected_models.json")
                .read_text(encoding="utf-8-sig")
            )

            expected = {
                "category": "cnn_category",
                "tags": "cnn_tags",
                "quality": "rf_quality_n150_d30"
            }

            actual = {
                task: selected[task]["model"]
                for task in expected
            }

            if actual != expected:
                raise RuntimeError(
                    "Model selection differs from the original experiment. "
                    "Adapt evaluation and inference scripts before continuing. "
                    f"Selected: {actual}"
                )

            print("MODEL SELECTION COMPATIBILITY PASSED")

        print(
            f"\nSTEP {index}/{len(STEPS)}:",
            " ".join(step),
            flush=True
        )

        subprocess.run(
            [
                sys.executable,
                str(target / "ml" / step[0]),
                *step[1:]
            ],
            cwd=target,
            check=True
        )

    print("REPRODUCTION COMPLETED")
    print("Results:", target)
    print("Original registered models were not modified")


def main():
    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--mode",
        choices=["verify", "plan", "reproduce"],
        default="verify"
    )

    args = parser.parse_args()

    if args.mode == "verify":
        verify()

    elif args.mode == "plan":
        show_plan()

    else:
        reproduce()


if __name__ == "__main__":
    main()
