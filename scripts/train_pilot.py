"""Engineering-only LightGBM smoke test; no skill claims or operational output."""
import argparse,json
from pathlib import Path
import numpy as np
from feature_schema import align,common_schema
from feature_engine import spatial_features
import lightgbm as lgb

def run(paths,out):
    samples=[np.load(p) for p in paths]
    schema=common_schema(samples)
    out.mkdir(parents=True,exist_ok=True)
    # Hold out entire initialization dates; pilot has only one positive episode.
    dates=[str(s["init"])[:10] for s in samples]
    train=[i for i,d in enumerate(dates) if d=="2026-09-15"]
    hold=[i for i,d in enumerate(dates) if d!="2026-09-15"]
    if not train or not hold: raise ValueError("Expected pilot date split")
    rng=np.random.default_rng(42)
    matrices=[]
    for s in samples:
        x=align(s["X"],json.loads(str(s["fields"])),schema)
        # Use native fields plus neighborhoods for a bounded subset in this smoke test.
        extra=[]
        for field in x[:8]:
            extra.extend(list(spatial_features(field).values())[1:])
        matrices.append(np.concatenate([x,np.stack(extra)]).reshape(len(schema)+24,-1).T)
    results={}
    for h,hazard in enumerate(samples[0]["hazards"]):
        name=str(hazard)
        X=[];Y=[]
        for i in train:
            s=samples[i]
            y=s["y"][h].ravel()
            valid=s["provisional_valid"][h].ravel()
            pos=np.flatnonzero(valid&(y==1))
            neg=np.flatnonzero(valid&(y==0))
            neg=rng.choice(neg,min(len(neg),10000),replace=False)
            ids=np.concatenate([pos,neg])
            X.append(matrices[i][ids]);Y.append(y[ids])
        y=np.concatenate(Y)
        if len(np.unique(y))<2:
            results[name]={"status":"skipped_single_class"}
            continue
        model=lgb.LGBMClassifier(n_estimators=30,num_leaves=15,random_state=42,n_jobs=2,verbosity=-1)
        model.fit(np.concatenate(X),y)
        model.booster_.save_model(str(out/(name+".txt")))
        for i in hold:
            pred=model.predict_proba(matrices[i])[:,1]
            if not np.isfinite(pred).all(): raise ValueError("Nonfinite prediction")
            np.savez_compressed(out/(name+"-"+dates[i]+".npz"),score=pred.reshape(samples[i]["lat"].shape),lat=samples[i]["lat"],lon=samples[i]["lon"])
        results[name]={"status":"engineering_only","positive":int(y.sum()),"negative":int(len(y)-y.sum()),"features":matrices[0].shape[1]}
    (out/"manifest.json").write_text(json.dumps({"warning":"Uncalibrated sampled scores; not forecast probabilities or skill estimates","schema":schema,"train_dates":sorted(set(dates[i] for i in train)),"holdout_dates":sorted(set(dates[i] for i in hold)),"results":results},indent=2))
    print(json.dumps(results))
if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("input",type=Path)
    p.add_argument("output",type=Path)
    a=p.parse_args()
    run(sorted(a.input.rglob("training.npz")),a.output)
