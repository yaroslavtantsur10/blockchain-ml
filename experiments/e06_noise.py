"""E06: paired Gaussian noise after resize, before PhotoCNN. No training."""
import sys, hashlib, json
from pathlib import Path
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from sklearn.metrics import accuracy_score, f1_score
import torch

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root / "ml"))
from cnn import PhotoCNN
from cnn_dataset import PhotoDataset, TAGS

lr3 = root / "reports/lr3"
out = root / "reports/lr4/ml"
fig = root / "reports/lr4/figures"
levels = [0, 10, 25, 50, 75]
seeds = list(range(42, 47))

def check(ok, msg):
    if not ok:
        raise ValueError(msg)

def plot(summary, examples):
    f, axes = plt.subplots(1,2,figsize=(10,4),layout="constrained")
    for ax, metric, name in zip(axes,["accuracy","macro_f1"],["Accuracy","Macro-F1"]):
        ax.errorbar(levels,summary[metric+"_mean"],yerr=summary[metric+"_std"],
                    marker="o",capsize=5,color="#18527b")
        ax.set(xticks=levels,ylim=(0,1.02),xlabel="Шум σ (шкала RGB 0–255)",ylabel=name)
        ax.grid(alpha=.22)
    f.suptitle("Стійкість PhotoCNN до гаусового шуму: середнє ± SD за 5 серіями")
    f.savefig(fig/"e06_robustness.png",dpi=200)
    plt.close(f)
    f, axes = plt.subplots(1,5,figsize=(11,2.7),layout="constrained")
    for ax,s,img in zip(axes,levels,examples):
        ax.imshow(img)
        ax.set_title(f"σ = {s}")
        ax.axis("off")
    f.suptitle("Те саме тестове фото за різних рівнів шуму (seed = 42)")
    f.savefig(fig/"e06_examples.png",dpi=200)
    plt.close(f)

@torch.inference_mode()
def main():
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    torch.backends.cudnn.benchmark = False
    torch.backends.cudnn.deterministic = True
    selection = json.loads((lr3/"models/selected_models.json").read_text(encoding="utf-8-sig"))
    item = selection["category"]
    path = root/item["file"]
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    check(digest == item["sha256"],"Selected model hash mismatch")
    ck = torch.load(path,map_location="cpu",weights_only=True)
    check(ck["task"]=="category" and ck["outputs"]==6 and ck["image_size"]==128
          and ck["tag_order"]==TAGS,"Unexpected checkpoint")
    model = PhotoCNN(6)
    model.load_state_dict(ck["state_dict"])
    model.to(device).eval()
    ds = PhotoDataset("category","test")
    keys = [r["image_hash"] for r in ds.records]
    ref = pd.read_csv(lr3/"test/cnn_category_predictions.csv").set_index("image_hash")
    check(len(set(keys))==len(ds)==len(ref)==2997 and ref.index.is_unique
          and set(keys)==set(ref.index),"Unexpected test set")
    ref = ref.loc[keys]
    y = ref.true_category.to_numpy()
    print("Device:",device,"Model:",path.name,"Test:",len(ds),flush=True)
    print("Reading images once...",flush=True)
    batches = []
    for x,t in torch.utils.data.DataLoader(ds,batch_size=32,shuffle=False,num_workers=0):
        batches.append(((x*255).round().byte(),t))
    check(np.array_equal(torch.cat([t for _,t in batches]).numpy(),y),"Labels differ")
    rows, examples = [], []
    raw = pd.DataFrame({"image_hash":keys,"true_category":y})
    for seed in seeds:
        for sigma in levels:
            gen = torch.Generator(device="cpu").manual_seed(seed)
            parts = []
            for x,_ in batches:
                z = x.float()
                if sigma:
                    z.add_(torch.randn(z.shape,generator=gen),alpha=sigma).clamp_(0,255)
                z.div_(255)
                if seed==42 and not parts:
                    examples.append(z[0].permute(1,2,0).numpy().copy())
                parts.append(model(z.to(device)).softmax(1).argmax(1).cpu())
            pred = torch.cat(parts).numpy()
            if sigma==0:
                diff = int((pred!=ref.predicted_category.to_numpy()).sum())
                check(diff==0,f"Clean predictions differ from LR3: {diff}. Check model and data.")
            raw[f"seed{seed}_sigma{sigma}"] = pred
            rows.append(dict(seed=seed,sigma=sigma,accuracy=accuracy_score(y,pred),
                         macro_f1=f1_score(y,pred,labels=list(range(6)),average="macro",zero_division=0)))
            print(f"seed={seed} sigma={sigma:2} Macro-F1={rows[-1]['macro_f1']:.5f}",flush=True)
    runs = pd.DataFrame(rows)
    summary = runs.groupby("sigma")[["accuracy","macro_f1"]].agg(["mean","std","min","max"])
    summary.columns = ["_".join(c) for c in summary.columns]
    summary["drop_f1"] = summary.loc[0,"macro_f1_mean"]-summary.macro_f1_mean
    out.mkdir(parents=True,exist_ok=True)
    fig.mkdir(parents=True,exist_ok=True)
    raw.to_csv(out/"e06_predictions.csv",index=False)
    runs.to_csv(out/"e06_runs.csv",index=False)
    summary.to_csv(out/"e06_summary.csv")
    plot(summary,examples)
    print(summary[["accuracy_mean","macro_f1_mean","macro_f1_std","drop_f1"]].round(5).to_string())
    print("Clean predictions match LR3. Drop at sigma=10 <= 0.10:",
          bool(summary.loc[10,"drop_f1"]<=0.10))
    print("E06 COMPLETED")

if __name__=="__main__":
    main()
