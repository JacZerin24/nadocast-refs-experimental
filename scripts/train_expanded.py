"""Multi-event engineering pilot. Not a calibrated or operational forecast."""
import argparse,json,re
from datetime import datetime,timedelta,timezone
from pathlib import Path
import numpy as np
from feature_schema import keys,align
from feature_engine import neighborhood_mean

HAZARDS=("tor","sig_tor","hail","sig_hail","wind","sig_wind")
BLOCKS=[("2026-08-25","2026-09-01"),("2026-10-08","2026-10-15")]
def partition(end):
    for a,b in BLOCKS:
        lo=datetime.fromisoformat(a).replace(tzinfo=timezone.utc)
        hi=datetime.fromisoformat(b).replace(tzinfo=timezone.utc)
        if lo<=end<hi: return "holdout"
    for a,b in BLOCKS:
        lo=datetime.fromisoformat(a).replace(tzinfo=timezone.utc)-timedelta(days=2)
        hi=datetime.fromisoformat(b).replace(tzinfo=timezone.utc)+timedelta(days=2)
        if lo<=end<hi: return "buffer"
    return "train"

def audit(paths):
    rows=[];reference=None;seen=set()
    for p in paths:
        with np.load(p,allow_pickle=False) as s:
            init=datetime.fromisoformat(str(s["init"]))
            end=datetime.fromisoformat(str(s["valid_end"]))
            lead=int(s["lead"])
            if init.utcoffset()!=timedelta(0) or end!=init+timedelta(hours=lead) or end in seen:
                raise ValueError("Invalid or duplicate valid time: "+str(p))
            seen.add(end)
            fields=json.loads(str(s["fields"]))
            names=keys(fields)
            for f in fields:
                match=re.search(r":d=(\d{10}):",f["inventory"])
                source=re.search(r"\.t(\d{2})z\.(?:mean|prob)\.f(\d+)\.",f["source"])
                if not match or match[1]!=init.strftime("%Y%m%d%H") or not source or int(source[1])!=init.hour or int(source[2])!=lead:
                    raise ValueError("Predictor initialization/lead mismatch: "+str(p))
            lat,lon=s["lat"],s["lon"]
            if lat.shape!=(211,358) or lon.shape!=lat.shape or not np.isfinite(lat).all() or not np.isfinite(lon).all():
                raise ValueError("Invalid grid")
            if reference is None: reference=(lat,lon)
            if not all(np.allclose(x,r,rtol=0,atol=1e-5) for x,r in zip((lat,lon),reference)):
                raise ValueError("Grid mismatch")
            x,y,v=s["X"],s["y"],s["provisional_valid"]
            if x.shape!=(len(names),*lat.shape) or not np.isfinite(x).all() or np.max(np.abs(x))>1e20:
                raise ValueError("Invalid predictors")
            if tuple(s["hazards"])!=HAZARDS or y.shape!=(6,*lat.shape) or v.shape!=y.shape or not np.isin(y,[0,1]).all():
                raise ValueError("Invalid labels")
            if s["finalized_valid"].any(): raise ValueError("Unexpected finalized labels")
            if np.any(y[1]>y[0]) or np.any(y[3]>y[2]) or np.any(y[5]>y[4]): raise ValueError("Non-nested labels")
            rows.append(dict(path=str(p),init=init.isoformat(),end=end.isoformat(),lead=lead,split=partition(end),fields=names,positive=(y.astype(bool)&v).sum(axis=(1,2)).tolist(),valid=v.sum(axis=(1,2)).tolist()))
    return rows

def neighborhood_fields(schema):
    # Prefer physically meaningful ingredients rather than arbitrary schema order.
    selected=[]
    for var in ("CAPE","CIN","HLCY","VWSH","PWAT","REFC","MXUPHL","DPT"):
        matches=[k for k in schema if k.split(":")[1]==var]
        selected.extend(matches[:2])
    return list(dict.fromkeys(selected))

def matrix(s,schema,spatial):
    x=align(s["X"],json.loads(str(s["fields"])),schema)
    extra=[neighborhood_mean(x[schema.index(k)],m*1.609344) for k in spatial for m in (25,50,100)]
    if extra: x=np.concatenate([x,np.stack(extra)])
    return x.reshape(x.shape[0],-1).T

def run(paths,out):
    import lightgbm as lgb
    from sklearn.metrics import average_precision_score,roc_auc_score
    out.mkdir(parents=True,exist_ok=True)
    if len(paths)!=50: raise ValueError("Expected exactly 50 expanded artifacts")
    rows=audit(paths)
    (out/"audit.json").write_text(json.dumps(rows,indent=2))
    train=[r for r in rows if r["split"]=="train"]
    hold=[r for r in rows if r["split"]=="holdout"]
    if not train or not hold: raise ValueError("Empty partition")
    schema=sorted(set.intersection(*(set(r["fields"]) for r in train)))
    if not schema: raise ValueError("Empty training schema")
    spatial=neighborhood_fields(schema)
    print("Audit:",json.dumps({"samples":len(rows),"splits":{k:sum(r["split"]==k for r in rows) for k in ("train","buffer","holdout")},"train_positive":np.sum([r["positive"] for r in train],axis=0).tolist(),"holdout_positive":np.sum([r["positive"] for r in hold],axis=0).tolist(),"native_fields":len(schema),"features":len(schema)+3*len(spatial)}),flush=True)
    rng=np.random.default_rng(42)
    xs=[[] for _ in HAZARDS];ys=[[] for _ in HAZARDS]
    for r in train:
        with np.load(r["path"],allow_pickle=False) as s:
            x=matrix(s,schema,spatial)
            y=s["y"].reshape(6,-1);v=s["provisional_valid"].reshape(6,-1)
            for h in range(6):
                if h==1: continue # no finalized significant tornado labels
                pos=np.flatnonzero(v[h]&(y[h]==1))
                neg=np.flatnonzero(v[h]&(y[h]==0))
                neg=rng.choice(neg,min(len(neg),2000),replace=False)
                ids=np.concatenate([pos,neg])
                xs[h].append(np.ascontiguousarray(x[ids]));ys[h].append(y[h,ids])
    models={};results={}
    for h,name in enumerate(HAZARDS):
        if not ys[h]:
            results[name]={"status":"skipped_no_finalized_intensity"};continue
        y=np.concatenate(ys[h]);x=np.concatenate(xs[h]);xs[h].clear();ys[h].clear()
        if len(np.unique(y))<2:
            results[name]={"status":"skipped_single_class"};continue
        model=lgb.LGBMClassifier(n_estimators=100,num_leaves=15,min_child_samples=30,learning_rate=.05,random_state=42,n_jobs=2,verbosity=-1)
        model.fit(x,y);model.booster_.save_model(str(out/(name+".txt")))
        models[h]=model
        results[name]={"status":"engineering_only","train_positive":int(y.sum()),"train_negative":int(len(y)-y.sum())}
        del x,y
    truth={h:[] for h in models};scores={h:[] for h in models}
    for r in hold:
        with np.load(r["path"],allow_pickle=False) as s:
            x=matrix(s,schema,spatial);y=s["y"].reshape(6,-1);v=s["provisional_valid"].reshape(6,-1)
            output={"lat":s["lat"],"lon":s["lon"],"valid_end":s["valid_end"]}
            for h,model in models.items():
                pred=model.booster_.predict(x).astype(np.float32)
                if not np.isfinite(pred).all(): raise ValueError("Nonfinite scores")
                truth[h].append(y[h,v[h]]);scores[h].append(pred[v[h]])
                output[HAZARDS[h]]=pred.reshape(s["lat"].shape)
            np.savez_compressed(out/("scores-"+r["end"][:13].replace(":","")+".npz"),**output)
    for h in models:
        y=np.concatenate(truth[h]);p=np.concatenate(scores[h]);name=HAZARDS[h]
        results[name].update(holdout_positive=int(y.sum()),holdout_cells=len(y),prevalence=float(y.mean()),average_precision=float(average_precision_score(y,p)) if y.any() else None,roc_auc=float(roc_auc_score(y,p)) if len(np.unique(y))==2 else None)
    manifest=dict(warning="Uncalibrated scores from report-selected samples; exploratory calendar-block holdout, not independent operational skill or forecast probabilities.",blocks=BLOCKS,buffer_hours=48,schema=schema,neighborhood_fields=spatial,results=results)
    (out/"manifest.json").write_text(json.dumps(manifest,indent=2))
    print("Results:",json.dumps(results),flush=True)

if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("input",type=Path);p.add_argument("output",type=Path)
    a=p.parse_args();run(sorted(a.input.rglob("training.npz")),a.output)
