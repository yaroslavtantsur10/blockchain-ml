import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "reports/lr4/reliability"

TESTS = [
    "test_retry.py",
    "test_transaction_journal.py",
    "test_transaction_recovery.py"
]

OUT.mkdir(parents=True, exist_ok=True)

wrapper = """
import runpy
import sys
from pathlib import Path

root = Path(sys.argv[1])
test = Path(sys.argv[2])

import listener
listener.ROOT = root

runpy.run_path(str(test), run_name="__main__")
"""

records = []

for series in range(1, 6):
    print(f"\nSERIES {series}/5", flush=True)

    for name in TESTS:
        with tempfile.TemporaryDirectory(
            prefix="photochain_e11_"
        ) as folder:
            temp_root = Path(folder)
            temp_oracle = temp_root / "oracle"
            temp_oracle.mkdir()

            test_copy = temp_oracle / name
            shutil.copy2(ROOT / "oracle" / name, test_copy)

            runner = temp_root / "run_test.py"
            runner.write_text(wrapper, encoding="utf-8")

            env = os.environ.copy()
            env["PYTHONPATH"] = os.pathsep.join([
                str(ROOT / "oracle"),
                str(ROOT),
                env.get("PYTHONPATH", "")
            ])

            result = subprocess.run(
                [
                    sys.executable,
                    str(runner),
                    str(temp_root),
                    str(test_copy)
                ],
                cwd=ROOT,
                env=env,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace"
            )

            log = OUT / f"series_{series}_{name}.log"

            log.write_text(
                result.stdout + "\n--- STDERR ---\n" + result.stderr,
                encoding="utf-8"
            )

            generated = (
                temp_root / "reports/lr3/oracle"
            )

            saved_reports = []

            if generated.exists():
                for report in generated.glob("*.json"):
                    target = OUT / (
                        f"series_{series}_{report.name}"
                    )
                    shutil.copy2(report, target)
                    saved_reports.append(target.name)

            records.append({
                "series": series,
                "test": name,
                "exit_code": result.returncode,
                "log": log.name,
                "reports": saved_reports
            })

            print(
                name,
                "PASSED" if result.returncode == 0 else "FAILED",
                flush=True
            )

            summary_path = OUT / "e11_test_runs.json"
            summary_path.write_text(
                json.dumps(records, indent=2),
                encoding="utf-8"
            )

            if result.returncode != 0:
                print(result.stdout)
                print(result.stderr)
                raise SystemExit(
                    "Test failed; remaining tests were not run"
                )

print("\nTEST RUNS:", len(records), "/ 15")
print("E11 SIMULATED RECOVERY TESTS COMPLETED")
