"""E05: paired bootstrap for fixed LR3 predictions; no retraining."""
from pathlib import Path
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

root = Path(__file__).resolve().parents[1]
src = root / "reports/lr3/test"
out = root / "reports/lr4/ml"
figs = root / "reports/lr4/figures"
B = 1000

def load(name, keys):
    df = pd.read_csv(src / (name + "_predictions.csv"))
    if df[keys].isna().any().any():
        raise ValueError(name + ": missing key")
    result = df.set_index(keys)
    if not result.index.is_unique:
        raise ValueError(name + ": duplicate keys")
    return result.sort_index()

def f1(y, p, micro=False):
    num = 2 * (y & p).sum(axis=0)
    den = y.sum(axis=0) + p.sum(axis=0)
    if micro:
        return num.sum() / max(1, den.sum())
    return np.divide(num, den, out=np.zeros_like(num, dtype=float), where=den>0).mean()

def compare(task, model, rng):
    keys = ["image_hash"]
    if task == "quality":
        keys += ["distortion", "severity"]
    a, b = load("baseline_"+task,keys), load(model,keys)
    if not a.index.equals(b.index) or len(a) != (9600 if task=="quality" else 2997):
        raise ValueError(task + ": unequal keys or unexpected sample count")
    if task=="quality":
        y = a.quality_target.to_numpy()
        if not np.array_equal(y,b.quality_target):
            raise ValueError("quality targets differ")
        errors = pd.DataFrame({k:abs(d.predicted_quality-y) for k,d in enumerate([a,b])})
        if not np.isfinite(errors.to_numpy()).all():
            raise ValueError("nonfinite error")
        groups = errors.groupby(level="image_hash")
        if not groups.size().eq(16).all():
            raise ValueError("expected 16 variants per original")
        e = groups.mean().to_numpy()
        n = len(e)
        def score(i):
            return e[i].mean(axis=0)
        sign = -1
    else:
        def matrix(df, truth):
            if task=="category":
                v = df["true_category" if truth else "predicted_category"].to_numpy()
                if not np.isin(v,np.arange(6)).all():
                    raise ValueError("invalid category")
                return v[:,None] == np.arange(6)
            tags = "water vegetation snow_ice sky architecture road rocks urban".split()
            v = df[[t+("_true" if truth else "_pred") for t in tags]].to_numpy()
            if not np.isin(v,[0,1]).all():
                raise ValueError("invalid tag")
            return v.astype(bool)
        y = matrix(a,True)
        if not np.array_equal(y,matrix(b,True)):
            raise ValueError("labels differ")
        u,v = matrix(a,False),matrix(b,False)
        n = len(y)
        def score(i):
            return f1(y[i],u[i]), f1(y[i],v[i])
        sign = 1
    base, selected = score(np.arange(n))
    samples = np.array([score(rng.integers(n,size=n)) for _ in range(B)])
    delta = sign*(samples[:,1]-samples[:,0])
    lo, hi = np.quantile(delta,[.025,.975])
    row = dict(task=task,model=model,metric="MAE" if sign<0 else "Macro-F1",
               originals=n,baseline=base,selected=selected,gain=sign*(selected-base),
               ci_low=lo,ci_high=hi,seed=42,bootstrap=B)
    raw = pd.DataFrame(dict(task=task,draw=np.arange(1,B+1),baseline=samples[:,0],
                            selected=samples[:,1],gain=delta))
    return row,raw

def main():
    rng = np.random.default_rng(42)
    rows,raw = zip(*(compare(t,m,rng) for t,m in [
        ("category","cnn_category"),("tags","cnn_tags"),("quality","rf_quality_n150_d30")]))
    df = pd.DataFrame(rows)
    out.mkdir(parents=True,exist_ok=True)
    figs.mkdir(parents=True,exist_ok=True)
    df.to_csv(out/"e05_summary.csv",index=False)
    pd.concat(raw).to_csv(out/"e05_bootstrap.csv",index=False)
    fig,axes = plt.subplots(1,3,figsize=(11,4),layout="constrained")
    for ax,r,title in zip(axes,rows,["Категорії","Теги (псевдомітки)","Технічна якість"]):
        ax.axhline(0,color="grey",ls="--")
        ax.vlines(0,r["ci_low"],r["ci_high"],color="#174f7a",lw=3)
        ax.scatter(0,r["gain"],color="#174f7a",s=60)
        ax.set(xticks=[],title=title,ylabel="Зменшення MAE, бали" if r["task"]=="quality" else "Приріст Macro-F1")
        ax.set_xlabel(f'{r["gain"]:.4f}  [{r["ci_low"]:.4f}; {r["ci_high"]:.4f}]')
    fig.suptitle("Перевага над базовою моделлю: оцінка та 95% довірчий інтервал")
    fig.savefig(figs/"e05_comparison.png",dpi=200)
    print(df[["task","metric","baseline","selected","gain","ci_low","ci_high"]].round(5).to_string(index=False))
    print("E05 PAIRED BOOTSTRAP COMPLETED")

if __name__=="__main__":
    main()
