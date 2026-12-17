import tkinter as tk
from tkinter import ttk, messagebox
from pathlib import Path

import pandas as pd
from PIL import ImageTk, ImageOps

from features import load_image

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data/processed"
REPORT = ROOT / "reports/lr3/data"

TAGS = {
    "water": "Water",
    "vegetation": "Vegetation",
    "snow_ice": "Snow / Ice",
    "sky": "Sky",
    "architecture": "Architecture",
    "road": "Road / Path",
    "rocks": "Rocks",
    "urban": "Urban environment"
}

manifest = pd.read_csv(DATA / "manifest.csv")
test = manifest[manifest["split"] == "test"]

sample = pd.concat([
    group.sample(n=20, random_state=42)
    for _, group in test.groupby("category")
]).sample(frac=1, random_state=42).reset_index(drop=True)

sample = sample.head(30).copy()

sample.to_csv(
    REPORT / "manual_sample.csv",
    index=False
)

output = REPORT / "manual_tags.csv"

columns = [
    "image_hash",
    *TAGS.keys(),
    "annotation_source"
]

if output.exists():
    saved = pd.read_csv(output)
else:
    saved = pd.DataFrame(columns=columns)

completed = set(saved["image_hash"])

pending = sample[
    ~sample["image_hash"].isin(completed)
].to_dict("records")

root = tk.Tk()
root.title("PhotoChain - Manual Annotation")
root.geometry("850x760")

progress = ttk.Label(
    root,
    font=("Arial", 16)
)
progress.pack(pady=10)

image_label = ttk.Label(root)
image_label.pack(pady=10)

frame = ttk.Frame(root)
frame.pack(pady=10)

variables = {}

for index, (tag, label) in enumerate(TAGS.items()):
    variables[tag] = tk.IntVar(value=0)

    ttk.Checkbutton(
        frame,
        text=label,
        variable=variables[tag]
    ).grid(
        row=index // 2,
        column=index % 2,
        sticky="w",
        padx=25,
        pady=6
    )

def show_image():
    if not pending:
        messagebox.showinfo(
            "Completed",
            "Manual annotation completed."
        )
        root.destroy()
        return

    record = pending[0]

    image = load_image(
        ROOT / record["image_path"]
    )

    image = ImageOps.contain(
        image,
        (600, 450)
    )

    photo = ImageTk.PhotoImage(image)

    image_label.configure(image=photo)
    image_label.image = photo

    progress.configure(
        text=f"Completed: {len(completed)} / {len(sample)}"
    )

    for variable in variables.values():
        variable.set(0)

def save_next():
    global saved

    if not pending:
        return

    record = pending[0]

    row = {
        "image_hash": record["image_hash"],
        **{
            tag: variable.get()
            for tag, variable in variables.items()
        },
        "annotation_source": "manual"
    }

    updated = pd.concat(
        [saved, pd.DataFrame([row])],
        ignore_index=True
    )

    temp = output.with_suffix(".tmp")
    updated.to_csv(temp, index=False)
    temp.replace(output)

    saved = updated
    completed.add(record["image_hash"])
    pending.pop(0)

    show_image()

ttk.Button(
    root,
    text="Save and next",
    command=save_next
).pack(pady=15)

ttk.Label(
    root,
    text="Select all visible tags. Leave absent tags unchecked."
).pack()

ttk.Button(
    root,
    text="Save progress and exit",
    command=root.destroy
).pack(pady=10)

show_image()
root.mainloop()

