"""E07: nested stratified RF learning curves on validation only."""
import json, time
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import sklearn
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import f1_score, accuracy_score
from sklearn.model_selection import train_test_split

ROOT = Path(__file__).resolve().parents[1]
PCTS = [10, 25, 50, 75, 100]
PARAMS = dict(n_estimators=100, max_depth=20, min_samples_leaf=2,
              max_features="sqrt", n_jobs=4)

def subsets(y, seed):
    idx = np.arange(len(y))
    result = {100:idx}
    for p in reversed(PCTS[:-1]):
        idx, _ = train_test_split(idx, train_size=round(len(y)*p/100),
                                  random_state=seed, stratify=y[idx])
        result[p] = np.sort(idx)
    return result

def main():
    out = ROOT/"reports/lr4/ml"
    figs = ROOT/"reports/lr4/figures"
    for folder in (out,figs):
        folder.mkdir(parents=True,exist_ok=True)
    cols = json.loads((ROOT/"reports/lr3/models/rf_metrics.json").read_text(
        encoding="utf-8-sig"))["feature_columns"]
    df = pd.read_csv(ROOT/"data/processed/features.csv")
    if len(cols)!=157 or set(cols)!=set(df)-{"image_hash","split","category","category_id"}:
        raise ValueError("Unexpected feature columns")
    if df.image_hash.isna().any() or not df.image_hash.is_unique:
        raise ValueError("Missing or repeated hashes")
    def data(split,n):
        part = df.loc[df.split==split]
        x = part[cols].to_numpy(dtype=np.float64)
        y = part.category_id.to_numpy()
        if len(y)!=n or not np.isfinite(x).all() or set(y)!=set(range(6)):
            raise ValueError("Invalid data: "+split)
        return x,y
    x,y = data("train",11204)
    v,t = data("validation",2802)
    rows = []
    print("Train:",len(y),"Validation:",len(t),"Features:",len(cols),flush=True)
    for seed in range(42,47):
        parts = subsets(y,seed)
        # Rotate order so no size is always measured first.
        for p in np.roll(PCTS,seed-42).tolist():
            idx = parts[p]
            a,b = x[idx],y[idx]
            model = RandomForestClassifier(**PARAMS, random_state=seed)
            start = time.perf_counter()
            model.fit(a,b)
            elapsed = time.perf_counter()-start
            pred = model.predict(v)
            score = f1_score(t,pred,average="macro",zero_division=0)
            rows.append(dict(seed=seed,percent=p,samples=len(idx),macro_f1=score,
                             accuracy=accuracy_score(t,pred),seconds=elapsed,
                             sklearn_version=sklearn.__version__))
            print(f"{len(rows):02}/25 seed={seed} train={p:3}% n={len(idx):5} "
                  f"F1={score:.5f} time={elapsed:.2f}s",flush=True)
    runs = pd.DataFrame(rows)
    summary = runs.groupby("percent")[["macro_f1","accuracy","seconds"]].agg(
        ["mean","std","min","median","max",lambda s:s.quantile(.95)])
    summary.columns = [a+"_"+("p95" if b.startswith("<") else b) for a,b in summary.columns]
    summary.insert(0,"samples",runs.groupby("percent").samples.first())
    runs.to_csv(out/"e07_runs.csv",index=False)
    summary.to_csv(out/"e07_summary.csv")
    f,axes = plt.subplots(1,2,figsize=(11,4.6),layout="constrained")
    for ax,key,label in zip(axes,["macro_f1","seconds"],["Macro-F1 (validation)","Час навчання, с"]):
        ax.errorbar(PCTS,summary[key+"_mean"],yerr=summary[key+"_std"],
                    marker="o",capsize=5,color="#18527b")
        ax.set(xticks=PCTS,xlabel="Частка навчальної вибірки, %",ylabel=label)
        ax.grid(alpha=.22)
    f.suptitle("Random Forest: якість і час навчання (середнє ± SD за 5 серіями)")
    f.savefig(figs/"e07_learning_curve.png",dpi=200)
    plt.close(f)
    print(summary[["samples","macro_f1_mean","macro_f1_std","accuracy_mean","seconds_mean"]].round(5).to_string())
    scores = summary.macro_f1_mean
    print(f"F1 gain 10 -> 100%: {scores.loc[100]-scores.loc[10]:+.5f}")
    print(f"F1 gain 75 -> 100%: {scores.loc[100]-scores.loc[75]:+.5f}")
    print("E07 COMPLETED")

if __name__=="__main__":
    main()
