"""E08: warm local analyze_file latency; LR3 sample, no network or retraining."""
from pathlib import Path
import sys, hashlib, json, time
import pandas as pd
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"ml"))

def stats(v):
    a = np.asarray(v,dtype=float)
    return dict(n=len(a),mean_ms=float(a.mean()),median_ms=float(np.median(a)),
                sd_ms=float(a.std(ddof=1)),min_ms=float(a.min()),max_ms=float(a.max()),
                p95_ms=float(np.percentile(a,95)),over_2s=int((a>2000).sum()))

def report(df,folder,figs,meta):
    groups = [df.loc[df.series==i,"total_ms"].to_numpy() for i in range(1,6)]
    runs = pd.DataFrame([dict(series=i,**stats(a)) for i,a in enumerate(groups,1)])
    total = stats(df.total_ms)
    summary = dict(**meta,**total,limit_ms=2000,nfr04_passed=total["p95_ms"]<=2000,
                   worst_series_p95_ms=float(runs.p95_ms.max()))
    runs.to_csv(folder/"e08_runs.csv", index=False)
    (folder/"e08_summary.json").write_text(json.dumps(summary,indent=2,allow_nan=False),encoding="utf-8")
    f,ax=plt.subplots(figsize=(8,4.6),layout="constrained")
    ax.boxplot(groups)
    ax.scatter(range(1,6),runs.p95_ms,marker="D",color="#ac4918",label="p95 серії",zorder=4)
    ax.axhline(total["p95_ms"],color="#18527b",ls="--",label=f'Загальний p95: {total["p95_ms"]:.2f} мс')
    ax.set(title="Час локального ML-аналізу після прогріву",xlabel="Серія (30 фото)",ylabel="Час на фото, мс")
    ax.grid(axis="y",alpha=.2)
    ax.legend()
    f.savefig(figs/"e08_latency.png",dpi=200)
    plt.close(f)
    print(runs.round(3).to_string(index=False))
    print(f'Overall p95: {total["p95_ms"]:.3f} ms | max: {total["max_ms"]:.3f} ms | over 2 s: {total["over_2s"]}')
    print("NFR-04 (p95 <= 2000 ms):","PASSED" if summary["nfr04_passed"] else "NOT MET")

def main():
    import torch
    from inference import PhotoChainML
    sample=pd.read_csv(ROOT/"reports/lr3/inference/inference_benchmark.csv")
    if len(sample)!=30 or sample.image_hash.nunique()!=30 or sorted(sample.true_category.value_counts())!=[5]*6:
        raise ValueError("Expected 30 unique LR3 photos, 5 per category")
    for r in sample.itertuples():
        if "0x"+hashlib.sha256((ROOT/r.image_path).read_bytes()).hexdigest()!=r.image_hash:
            raise ValueError("LR3 file mismatch: "+r.image_path)
    folder=ROOT/"reports/lr4/ml"
    figs=ROOT/"reports/lr4/figures"
    for p in (folder,figs):
        p.mkdir(parents=True,exist_ok=True)
    start=time.perf_counter()
    engine=PhotoChainML()
    def sync():
        if str(engine.device).startswith("cuda"):
            torch.cuda.synchronize(engine.device)
    sync()
    load=time.perf_counter()-start
    print("Device:",engine.device,"Load seconds:",round(load,4),flush=True)
    for path in sample.image_path.iloc[:3]:
        engine.analyze_file(ROOT/path)
    sync()
    rows=[]
    for i in range(1,6):
        seed=41+i
        for j,r in enumerate(sample.sample(frac=1,random_state=seed).itertuples(),1):
            path=ROOT/r.image_path
            sync()
            start=time.perf_counter_ns()
            res=engine.analyze_file(path)
            sync()
            ms=(time.perf_counter_ns()-start)/1e6
            if (res["imageHash"]!=r.image_hash or res["modelHash"]!=engine.model_hash
                    or res["isStub"] is not False or res["modelVersion"]!="1.0.0"):
                raise ValueError("Invalid prediction metadata: "+r.image_path)
            rows.append(dict(series=i,seed=seed,position=j,image_hash=r.image_hash,
                             category=r.true_category,prediction=res["category"],total_ms=ms,
                             internal_ms=1000*res["inferenceSeconds"]))
        print(f"Series {i}/5 completed",flush=True)
    df=pd.DataFrame(rows)
    df.to_csv(folder/"e08_raw.csv",index=False)
    report(df,folder,figs,dict(device=str(engine.device),model_hash=engine.model_hash,
        load_seconds=load,warmup_calls=3,unique_photos=30,torch_version=str(torch.__version__),
        scope="Warm analyze_file including local read and CUDA synchronization; no HTTP"))
    print("E08 COMPLETED")

if __name__=="__main__":
    main()
