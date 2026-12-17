import ast
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

source = ROOT / "ml/train_baseline.py"
output = ROOT / "ml/train_random_forest.py"

code = source.read_text(encoding="utf-8-sig")

code = code.replace(
    "from sklearn.linear_model import LogisticRegression, LinearRegression",
    "from sklearn.ensemble import RandomForestClassifier, RandomForestRegressor"
)

tree = ast.parse(code)

replacements = {
    "category_model": """category_model = RandomForestClassifier(
    n_estimators=100,
    max_depth=20,
    min_samples_leaf=2,
    max_features="sqrt",
    random_state=SEED,
    n_jobs=4
)""",
    "tag_model": """tag_model = OneVsRestClassifier(
    RandomForestClassifier(
        n_estimators=100,
        max_depth=20,
        min_samples_leaf=2,
        max_features="sqrt",
        random_state=SEED,
        n_jobs=4
    ),
    n_jobs=1
)""",
    "quality_model": """quality_model = RandomForestRegressor(
    n_estimators=100,
    max_depth=20,
    min_samples_leaf=2,
    max_features=0.5,
    random_state=SEED,
    n_jobs=4
)"""
}

lines = code.splitlines()
changes = []

for node in tree.body:
    if isinstance(node, ast.Assign):
        for target in node.targets:
            if (
                isinstance(target, ast.Name)
                and target.id in replacements
            ):
                changes.append((
                    node.lineno - 1,
                    node.end_lineno,
                    replacements[target.id]
                ))

assert len(changes) == 3

for start, end, replacement in sorted(
    changes, reverse=True
):
    lines[start:end] = replacement.splitlines()

code = "\n".join(lines) + "\n"

code = code.replace(
    "baseline_", "rf_"
)

code = code.replace(
    "ALL BASELINE MODELS TRAINED",
    "ALL RANDOM FOREST MODELS TRAINED"
)

code = code.replace(
    "BASELINE TRAINING PASSED",
    "RANDOM FOREST TRAINING PASSED"
)

code = code.replace(
    "from sklearn.pipeline import Pipeline\n",
    ""
)

code = code.replace(
    "from sklearn.preprocessing import StandardScaler\n",
    ""
)

compile(code, str(output), "exec")

output.write_text(code, encoding="utf-8")

print("Created:", output)
print("Replaced models:", len(changes))
print("RANDOM FOREST SCRIPT CREATED")
