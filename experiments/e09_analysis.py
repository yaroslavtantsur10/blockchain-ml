from pathlib import Path

import numpy as np
import pandas as pd
import matplotlib.pyplot as plt

ROOT = Path.cwd()
OUT = ROOT / "reports/lr4/centralized"
FIG = ROOT / "reports/lr4/figures"

df = pd.read_csv(OUT / "e09_raw.csv")

if len(df) != 5 or not df["success"].astype(str).str.lower().eq("true").all():
    raise ValueError("Expected five successful scenarios")

central = df["central_http_seconds"].to_numpy()
hardhat = df["hardhat_e04_seconds"].to_numpy()

if not np.isfinite(central).all() or not np.isfinite(hardhat).all():
    raise ValueError("Invalid timing values")

FIG.mkdir(parents=True, exist_ok=True)

x = np.arange(len(df))
width = 0.37

fig, ax = plt.subplots(figsize=(9, 5))

ax.bar(
    x - width / 2, central, width,
    label="Централізований прототип"
)

ax.bar(
    x + width / 2, hardhat, width,
    label="PhotoChain / Hardhat"
)

ax.set_xticks(x)
ax.set_xticklabels(df["scenario"].astype(str))
ax.set_xlabel("Номер сценарію")
ax.set_ylabel("Час, с")
ax.set_title("Тривалість сценаріїв для однакових фото")
ax.grid(axis="y", alpha=0.25)
ax.legend()

fig.tight_layout()
fig.savefig(FIG / "e09_scenarios.png", dpi=180)
plt.close(fig)

means_central = [central.mean(), central[1:].mean()]
means_hardhat = [hardhat.mean(), hardhat[1:].mean()]

fig, ax = plt.subplots(figsize=(9, 5))

positions = np.arange(2)

ax.bar(
    positions - width / 2, means_central, width,
    label="Централізований прототип"
)

ax.bar(
    positions + width / 2, means_hardhat, width,
    label="PhotoChain / Hardhat"
)

ax.set_xticks(positions)
ax.set_xticklabels([
    "Усі 5 сценаріїв",
    "Сценарії 2–5"
])
ax.set_ylabel("Середній час, с")
ax.set_title("Порівняння середньої тривалості сценаріїв")
ax.grid(axis="y", alpha=0.25)
ax.legend()

fig.tight_layout()
fig.savefig(FIG / "e09_means.png", dpi=180)
plt.close(fig)

print("All scenarios:")
print(f"  Central: {central.mean():.4f} s")
print(f"  Hardhat: {hardhat.mean():.4f} s")

print("Scenarios 2–5:")
print(f"  Central: {central[1:].mean():.4f} s")
print(f"  Hardhat: {hardhat[1:].mean():.4f} s")

print("E09 FIGURES CREATED")
